import asyncio
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
import hmac
import ipaddress
import logging
import time
from typing import Optional
from fastapi import FastAPI, Request, WebSocket, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
import jwt
import httpx
import websockets

from app.config import settings
from app.forwarder import forward_request, get_http_client, close_http_client
from app.cache import (
    get_cached_access_state,
    cache_access_state,
    evict_redis_user_access,
    close_redis,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s")
logger = logging.getLogger("api-gateway")

RAW_ORIGINS = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip() and o.strip() != "*"]
ALLOWED_ORIGINS = RAW_ORIGINS or [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

PUBLIC_EXACT_PATHS = {
    "/api/auth/register-request",
    "/api/auth/login-request",
    "/api/auth/verify-otp",
    "/api/auth/refresh-token",
    "/api/auth/logout",
    "/health",
    "/docs",
    "/openapi.json",
}

AUTH_OTP_RATE_PATHS = {
    "/api/auth/register-request",
    "/api/auth/login-request",
    "/api/auth/verify-otp",
}

SERVICE_ROUTES = {
    "/api/auth": settings.AUTH_SERVICE_URL,
    "/api/finance": settings.FINANCE_SERVICE_URL,
    "/api/categories": settings.CATEGORY_SERVICE_URL,
    "/api/analytics": settings.ANALYTICS_SERVICE_URL,
    "/api/attachments": settings.ATTACHMENT_SERVICE_URL,
    "/api/notifications": settings.NOTIFICATION_SERVICE_URL,
    "/api/integrations": settings.INTEGRATION_SERVICE_URL,
}

# Bounded LRU cache + singleflight for live account/session revocation checks
_ACCESS_STATE_CACHE: "OrderedDict[tuple, tuple[float, dict]]" = OrderedDict()
_ACCESS_INFLIGHT: dict = {}
_ACCESS_CACHE_TTL_SEC = 5.0
_ACCESS_STALE_MAX_SEC = 12.0
_ACCESS_CACHE_MAX_SIZE = 5000

# Sliding-window IP rate limiter for public OTP endpoints
_IP_RATE_BUCKETS: "OrderedDict[str, deque]" = OrderedDict()
_IP_RATE_WINDOW_SEC = 60.0
_IP_RATE_MAX_REQ = 45
_IP_RATE_MAX_KEYS = 5000


def _parse_trusted_networks(spec: str):
    nets = []
    for part in (spec or "").split(","):
        p = part.strip()
        if not p:
            continue
        try:
            if "/" in p:
                nets.append(ipaddress.ip_network(p, strict=False))
            else:
                addr = ipaddress.ip_address(p)
                nets.append(ipaddress.ip_network(f"{addr}/{addr.max_prefixlen}", strict=False))
        except ValueError:
            continue
    return nets


_TRUSTED_NETWORKS = _parse_trusted_networks(settings.TRUSTED_PROXIES)


def _is_trusted_proxy_ip(host: str) -> bool:
    if not host:
        return False
    if host == "localhost":
        return True
    try:
        addr = ipaddress.ip_address(host)
        return any(addr in net for net in _TRUSTED_NETWORKS)
    except ValueError:
        return False


def _resolve_real_client_ip(request: Request) -> str:
    peer_host = request.client.host if request.client else "127.0.0.1"
    if _is_trusted_proxy_ip(peer_host):
        xff = request.headers.get("X-Forwarded-For")
        if xff:
            candidate = xff.split(",")[0].strip()
            if candidate:
                return candidate[:50]
    return peer_host[:50]


def _check_ip_rate_limit(ip: str) -> bool:
    now = time.monotonic()
    dq = _IP_RATE_BUCKETS.get(ip)
    if dq is None:
        if len(_IP_RATE_BUCKETS) >= _IP_RATE_MAX_KEYS:
            _IP_RATE_BUCKETS.popitem(last=False)
        dq = deque()
        _IP_RATE_BUCKETS[ip] = dq
    else:
        _IP_RATE_BUCKETS.move_to_end(ip)

    while dq and (now - dq[0]) > _IP_RATE_WINDOW_SEC:
        dq.popleft()
    if len(dq) >= _IP_RATE_MAX_REQ:
        return False
    dq.append(now)
    return True


def _cache_put_access_state(cache_key: tuple, value: dict):
    now = time.monotonic()
    if cache_key in _ACCESS_STATE_CACHE:
        _ACCESS_STATE_CACHE.move_to_end(cache_key)
    _ACCESS_STATE_CACHE[cache_key] = (now, value)
    while len(_ACCESS_STATE_CACHE) > _ACCESS_CACHE_MAX_SIZE:
        _ACCESS_STATE_CACHE.popitem(last=False)


def _evict_user_from_access_cache(user_id: Optional[str] = None):
    if not user_id:
        _ACCESS_STATE_CACHE.clear()
        return
    stale_keys = [k for k in _ACCESS_STATE_CACHE if k[0] == user_id]
    for k in stale_keys:
        _ACCESS_STATE_CACHE.pop(k, None)


@asynccontextmanager
async def lifespan(app: FastAPI):
    client = get_http_client()
    await asyncio.gather(
        *[client.get(f"{base}/health", timeout=2.0) for base in SERVICE_ROUTES.values()],
        return_exceptions=True,
    )
    yield
    await close_redis()
    await close_http_client()


app = FastAPI(
    title="FINPULSE API Gateway",
    version="1.0.0",
    description="Cổng API tập trung điều phối toàn bộ cụm Vi dịch vụ FINPULSE",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


def _is_admin_protected_path(path: str) -> bool:
    norm = path.rstrip("/")
    if norm == "/api/admin" or norm.startswith("/api/admin/"):
        return True
    for prefix in SERVICE_ROUTES:
        if norm == f"{prefix}/admin" or norm.startswith(f"{prefix}/admin/"):
            return True
    return False


def _is_internal_path(path: str) -> bool:
    segments = [seg for seg in path.split("/") if seg]
    return "internal" in segments


def _is_local_or_internal_metrics_caller(request: Request) -> bool:
    key = request.headers.get("X-Internal-Service-Key")
    if key and hmac.compare_digest(key, settings.INTERNAL_SERVICE_KEY):
        return True
    host = request.client.host if request.client else ""
    if host == "localhost":
        return not request.headers.get("X-Forwarded-For")
    try:
        addr = ipaddress.ip_address(host)
        if addr.is_loopback or addr.is_private:
            if not request.headers.get("X-Forwarded-For"):
                return True
    except ValueError:
        pass
    return False


async def _fetch_live_access_state(cache_key: tuple, user_id: str, session_id: Optional[str], fallback_role: str, is_mutation: bool = False) -> dict:
    try:
        params = {"user_id": user_id}
        if session_id:
            params["session_id"] = session_id
        client = get_http_client()
        resp = await client.get(
            f"{settings.AUTH_SERVICE_URL}/api/auth/internal/access-check",
            params=params,
            headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
            timeout=2.5,
        )
        if resp.status_code == 200:
            result = resp.json().get("data") or {"valid": True, "role": fallback_role}
            _cache_put_access_state(cache_key, result)
            await cache_access_state(user_id, session_id, result, ttl_seconds=45)
            return result
    except Exception as e:
        logger.warning(f"Live access check error: {e}")

    # Fail-closed on mutations; allow short stale window for read-only calls only
    if not is_mutation:
        stale = _ACCESS_STATE_CACHE.get(cache_key)
        if stale and (time.monotonic() - stale[0]) < _ACCESS_STALE_MAX_SEC:
            return stale[1]
    return {
        "valid": False,
        "code": "AUTH_SERVICE_UNAVAILABLE",
        "message": "Dịch vụ xác thực tạm thời không phản hồi, vui lòng thử lại",
        "status_code": 503,
    }


async def verify_live_access_state(user_id: str, session_id: Optional[str], fallback_role: str, is_mutation: bool = False) -> dict:
    cache_key = (user_id, session_id or "")
    now = time.monotonic()
    cached = _ACCESS_STATE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _ACCESS_CACHE_TTL_SEC:
        _ACCESS_STATE_CACHE.move_to_end(cache_key)
        return cached[1]

    redis_cached = await get_cached_access_state(user_id, session_id)
    if redis_cached is not None:
        _cache_put_access_state(cache_key, redis_cached)
        return redis_cached

    inflight = _ACCESS_INFLIGHT.get(cache_key)
    if inflight is None:
        inflight = asyncio.create_task(
            _fetch_live_access_state(cache_key, user_id, session_id, fallback_role, is_mutation=is_mutation)
        )
        _ACCESS_INFLIGHT[cache_key] = inflight
        inflight.add_done_callback(lambda _: _ACCESS_INFLIGHT.pop(cache_key, None))

    return await inflight


def get_cors_headers(request: Request) -> dict:
    origin = request.headers.get("origin", "")
    allowed_origin = origin if origin in ALLOWED_ORIGINS else ALLOWED_ORIGINS[0]
    return {
        "Access-Control-Allow-Origin": allowed_origin,
        "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, PATCH, OPTIONS",
        "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, Origin, User-Agent, X-Requested-With, X-Refresh-Token, Idempotency-Key",
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Max-Age": "86400",
        "Vary": "Origin",
    }


@app.middleware("http")
async def gateway_auth_and_proxy_middleware(request: Request, call_next):
    if request.method == "OPTIONS":
        return Response(status_code=204, headers=get_cors_headers(request))

    path = request.url.path
    norm_path = path.rstrip("/") or "/"

    if norm_path == "/health":
        return JSONResponse({"status": "ok", "service": "api-gateway"}, headers=get_cors_headers(request))

    if norm_path == "/metrics":
        if not _is_local_or_internal_metrics_caller(request):
            return JSONResponse(
                status_code=403,
                content={"success": False, "error": {"code": "FORBIDDEN", "message": "Metrics chỉ phục vụ giám sát nội bộ"}},
                headers=get_cors_headers(request),
            )
        return await call_next(request)

    if _is_internal_path(path):
        return JSONResponse(
            status_code=403,
            content={"success": False, "error": {"code": "FORBIDDEN", "message": "Không có quyền truy cập endpoint nội bộ từ bên ngoài"}},
            headers=get_cors_headers(request),
        )

    real_ip = _resolve_real_client_ip(request)
    if request.method == "POST" and norm_path in AUTH_OTP_RATE_PATHS:
        if not _check_ip_rate_limit(real_ip):
            return JSONResponse(
                status_code=429,
                content={
                    "success": False,
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "Quá nhiều yêu cầu xác thực từ địa chỉ IP của bạn. Vui lòng thử lại sau 1 phút",
                    },
                },
                headers=get_cors_headers(request),
            )

    target_base = None
    for prefix, base_url in SERVICE_ROUTES.items():
        if path == prefix or path.startswith(f"{prefix}/"):
            target_base = base_url
            break

    is_gateway_admin_route = _is_admin_protected_path(path) and (norm_path.startswith("/api/admin/") or norm_path == "/api/admin")

    if not target_base and not is_gateway_admin_route:
        resp = await call_next(request)
        for k, v in get_cors_headers(request).items():
            resp.headers[k] = v
        return resp

    is_public = (
        norm_path in PUBLIC_EXACT_PATHS
        or norm_path.startswith("/docs/")
        or (request.method == "GET" and norm_path.startswith("/api/attachments/") and norm_path.endswith("/view"))
        or (request.method == "GET" and norm_path.startswith("/api/integrations/apps/") and norm_path.endswith("/logo"))
        or (request.method == "POST" and norm_path.startswith("/api/integrations/webhooks/") and norm_path.endswith("/push"))
    )
    injected_headers = {
        "X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY,
        "X-Forwarded-For": real_ip,
    }

    caller_uid: Optional[str] = None
    if not is_public:
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": {"code": "UNAUTHORIZED", "message": "Yêu cầu Bearer Token xác thực"}},
                headers=get_cors_headers(request),
            )
        token = auth_header.split(" ", 1)[1].strip()
        try:
            claims = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
            if claims.get("type") != "access":
                return JSONResponse(
                    status_code=401,
                    content={"success": False, "error": {"code": "INVALID_TOKEN", "message": "Token không phải Access Token"}},
                    headers=get_cors_headers(request),
                )

            is_mutation = request.method in ("POST", "PUT", "DELETE", "PATCH")
            live_state = await verify_live_access_state(
                user_id=claims["sub"],
                session_id=claims.get("sid"),
                fallback_role=claims.get("role", "USER"),
                is_mutation=is_mutation,
            )
            if not live_state.get("valid", True):
                err_code = live_state.get("code", "SESSION_REVOKED")
                err_status = live_state.get("status_code") or (403 if err_code == "ACCOUNT_LOCKED" else 401)
                return JSONResponse(
                    status_code=err_status,
                    content={
                        "success": False,
                        "error": {
                            "code": err_code,
                            "message": live_state.get("message", "Phiên đăng nhập không còn hiệu lực"),
                        },
                    },
                    headers=get_cors_headers(request),
                )

            user_role = live_state.get("role") or claims.get("role", "USER")
            if _is_admin_protected_path(path) and user_role != "ADMIN":
                return JSONResponse(
                    status_code=403,
                    content={"success": False, "error": {"code": "FORBIDDEN", "message": "Chỉ Quản trị viên (ADMIN) mới có quyền truy cập khu vực này"}},
                    headers=get_cors_headers(request),
                )
            caller_uid = claims["sub"]
            request.state.user_claims = {
                "sub": caller_uid,
                "role": user_role,
                "email": claims.get("email", ""),
            }
            injected_headers["X-User-Id"] = caller_uid
            injected_headers["X-User-Role"] = user_role
            injected_headers["X-User-Email"] = claims.get("email", "")
        except jwt.ExpiredSignatureError:
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": {"code": "TOKEN_EXPIRED", "message": "Access Token đã hết hạn"}},
                headers=get_cors_headers(request),
            )
        except Exception:
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": {"code": "INVALID_TOKEN", "message": "Token không hợp lệ"}},
                headers=get_cors_headers(request),
            )

    if is_gateway_admin_route:
        resp = await call_next(request)
        for k, v in get_cors_headers(request).items():
            resp.headers[k] = v
        return resp

    target_url = f"{target_base}{path}"
    try:
        resp = await forward_request(target_url, request, injected_headers)
        if request.method in ("POST", "PUT", "DELETE"):
            if norm_path == "/api/auth/logout" or norm_path.startswith("/api/auth/sessions"):
                _evict_user_from_access_cache(caller_uid)
                await evict_redis_user_access(caller_uid)
            elif norm_path.startswith("/api/auth/admin/users"):
                parts = [p for p in norm_path.split("/") if p]
                target_uid = parts[4] if len(parts) >= 5 else None
                _evict_user_from_access_cache(target_uid)
                await evict_redis_user_access(target_uid)
        for k, v in get_cors_headers(request).items():
            resp.headers[k] = v
        return resp
    except httpx.ConnectError:
        return JSONResponse(
            status_code=503,
            content={"success": False, "error": {"code": "SERVICE_UNAVAILABLE", "message": "Dịch vụ đích tạm thời không phản hồi, vui lòng thử lại"}},
            headers=get_cors_headers(request),
        )
    except Exception as e:
        logger.exception("Error forwarding to %s: %s", target_url, e)
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": {"code": "GATEWAY_ERROR", "message": "Cổng kết nối dịch vụ gặp sự cố tạm thời, vui lòng thử lại sau"}},
            headers=get_cors_headers(request),
        )


# --- ADMIN PLATFORM OVERVIEW (API Composition Pattern) ---
@app.get("/api/admin/overview")
async def get_admin_platform_overview():
    internal_headers = {"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY}
    client = get_http_client()

    async def fetch_internal_data(url: str, fallback):
        try:
            r = await client.get(url, headers=internal_headers, timeout=3.5)
            if r.status_code == 200:
                data = r.json().get("data")
                return data if data is not None else fallback
        except Exception as e:
            logger.warning(f"Admin overview partial fetch failed ({url}): {e}")
        return fallback

    auth_stats, adoption_stats, category_stats, storage_stats, recent_broadcasts, integration_stats = await asyncio.gather(
        fetch_internal_data(f"{settings.AUTH_SERVICE_URL}/api/auth/internal/stats", {}),
        fetch_internal_data(f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/stats", {}),
        fetch_internal_data(f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/stats", {}),
        fetch_internal_data(f"{settings.ATTACHMENT_SERVICE_URL}/api/attachments/internal/stats", {}),
        fetch_internal_data(f"{settings.NOTIFICATION_SERVICE_URL}/api/notifications/internal/broadcasts?limit=5", []),
        fetch_internal_data(f"{settings.INTEGRATION_SERVICE_URL}/api/integrations/internal/stats", {}),
    )

    return {
        "success": True,
        "data": {
            "users": auth_stats,
            "adoption": adoption_stats,
            "categories": category_stats,
            "storage": storage_stats,
            "recent_broadcasts": recent_broadcasts,
            "integrations": integration_stats,
        },
    }


@app.post("/api/admin/jobs/execute-recurring")
async def admin_trigger_recurring_sweep(request: Request):
    internal_headers = {"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY}
    claims = getattr(request.state, "user_claims", {}) or {}
    ip = _resolve_real_client_ip(request)

    client = get_http_client()
    try:
        resp = await client.post(
            f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/recurring/execute-due",
            headers=internal_headers,
            timeout=15.0,
        )
    except Exception as e:
        logger.warning(f"Recurring sweep connection error: {e}")
        return JSONResponse(
            status_code=503,
            content={"success": False, "error": {"code": "FINANCE_UNAVAILABLE", "message": "Dịch vụ tài chính tạm thời không phản hồi"}},
        )

    if resp.status_code != 200:
        return JSONResponse(
            status_code=502,
            content={"success": False, "error": {"code": "RECURRING_JOB_FAILED", "message": "Thực thi quét giao dịch định kỳ thất bại tại dịch vụ tài chính"}},
        )

    data = resp.json().get("data", {})
    executed_count = data.get("executed_count", 0)

    try:
        await client.post(
            f"{settings.AUTH_SERVICE_URL}/api/auth/internal/audit-logs",
            json={
                "admin_id": claims.get("sub"),
                "admin_email": claims.get("email") or "admin",
                "action": "RUN_RECURRING_JOB",
                "target_type": "SYSTEM",
                "target_label": "recurring-worker",
                "detail": f"Quét giao dịch định kỳ toàn hệ thống (tạo {executed_count} giao dịch)",
                "ip_address": ip[:50],
            },
            headers=internal_headers,
            timeout=3.0,
        )
    except Exception as e:
        logger.warning(f"Failed to record admin recurring audit log: {e}")

    return {
        "success": True,
        "data": data,
        "message": f"Đã quét và tạo {executed_count} giao dịch định kỳ đến hạn",
    }


# Proxy WebSocket connections directly to notification-service (supports short-lived ticket or legacy token)
@app.websocket("/ws")
@app.websocket("/api/notifications/ws")
async def websocket_proxy(client_ws: WebSocket):
    raw_ticket = client_ws.query_params.get("ticket")
    raw_token = client_ws.query_params.get("token")
    credential = raw_ticket or raw_token
    if not credential:
        await client_ws.close(code=1008)
        return

    expected_types = ("ws_ticket", "access") if raw_ticket else ("access", "ws_ticket")
    try:
        claims = jwt.decode(credential, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        if claims.get("type") not in expected_types:
            await client_ws.close(code=1008)
            return
    except Exception:
        await client_ws.close(code=1008)
        return

    await client_ws.accept()

    live_state = await verify_live_access_state(
        user_id=claims["sub"],
        session_id=claims.get("sid"),
        fallback_role=claims.get("role", "USER"),
    )
    if not live_state.get("valid", True):
        await client_ws.close(code=1008)
        return

    backend_url = settings.NOTIFICATION_SERVICE_URL.replace("http://", "ws://").replace("https://", "wss://")
    target_ws_url = f"{backend_url}/ws?token={credential}"

    try:
        async with websockets.connect(target_ws_url) as server_ws:
            async def client_to_server():
                try:
                    while True:
                        msg = await client_ws.receive_text()
                        await server_ws.send(msg)
                except Exception:
                    return

            async def server_to_client():
                try:
                    while True:
                        msg = await server_ws.recv()
                        await client_ws.send_text(msg)
                except Exception:
                    return

            async def watch_access_state():
                while True:
                    await asyncio.sleep(2.5)
                    state = await verify_live_access_state(
                        user_id=claims["sub"],
                        session_id=claims.get("sid"),
                        fallback_role=claims.get("role", "USER"),
                    )
                    if not state.get("valid", True):
                        try:
                            await client_ws.close(code=1008)
                        except Exception as close_err:
                            logger.debug("WS revocation close ignored: %s", close_err)
                        return

            tasks = [
                asyncio.create_task(client_to_server()),
                asyncio.create_task(server_to_client()),
                asyncio.create_task(watch_access_state()),
            ]
            _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
    except Exception as e:
        logger.warning(f"WebSocket proxy disconnected: {e}")
    finally:
        try:
            await client_ws.close()
        except Exception as final_err:
            logger.debug("WS final close ignored: %s", final_err)
