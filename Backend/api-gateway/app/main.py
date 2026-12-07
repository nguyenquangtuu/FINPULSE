import asyncio
import logging
import time
from typing import Optional
from fastapi import FastAPI, Request, HTTPException, status, WebSocket, WebSocketDisconnect, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
import jwt
import httpx
import websockets

from app.config import settings
from app.forwarder import forward_request, get_http_client, close_http_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s")
logger = logging.getLogger("api-gateway")

app = FastAPI(
    title="FINPULSE API Gateway",
    version="1.0.0",
    description="Cổng API tập trung điều phối toàn bộ cụm Vi dịch vụ FINPULSE",
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PUBLIC_PREFIXES = (
    "/api/auth/register-request",
    "/api/auth/login-request",
    "/api/auth/verify-otp",
    "/api/auth/refresh-token",
    "/api/auth/logout",
    "/health",
    "/metrics",
    "/docs",
    "/openapi.json",
)

SERVICE_ROUTES = {
    "/api/auth": settings.AUTH_SERVICE_URL,
    "/api/finance": settings.FINANCE_SERVICE_URL,
    "/api/categories": settings.CATEGORY_SERVICE_URL,
    "/api/analytics": settings.ANALYTICS_SERVICE_URL,
    "/api/attachments": settings.ATTACHMENT_SERVICE_URL,
    "/api/notifications": settings.NOTIFICATION_SERVICE_URL,
}

Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

# Short-lived in-memory cache + singleflight for live account/session revocation checks (0-second flush on auth mutations)
_ACCESS_STATE_CACHE: dict = {}
_ACCESS_INFLIGHT: dict = {}
_ACCESS_CACHE_TTL_SEC = 60.0


@app.on_event("startup")
async def on_gateway_startup():
    client = get_http_client()
    await asyncio.gather(
        *[client.get(f"{base}/health", timeout=2.0) for base in SERVICE_ROUTES.values()],
        return_exceptions=True,
    )


@app.on_event("shutdown")
async def on_gateway_shutdown():
    await close_http_client()


async def _fetch_live_access_state(cache_key: tuple, user_id: str, session_id: Optional[str], fallback_role: str) -> dict:
    try:
        params = {"user_id": user_id}
        if session_id:
            params["session_id"] = session_id
        client = get_http_client()
        resp = await client.get(
            f"{settings.AUTH_SERVICE_URL}/api/auth/internal/access-check",
            params=params,
            headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
            timeout=2.0,
        )
        if resp.status_code == 200:
            result = resp.json().get("data") or {"valid": True, "role": fallback_role}
            _ACCESS_STATE_CACHE[cache_key] = (time.monotonic(), result)
            return result
    except Exception as e:
        logger.warning(f"Live access check fallback due to error: {e}")

    return {"valid": True, "role": fallback_role}


async def verify_live_access_state(user_id: str, session_id: Optional[str], fallback_role: str) -> dict:
    cache_key = (user_id, session_id or "")
    now = time.monotonic()
    cached = _ACCESS_STATE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _ACCESS_CACHE_TTL_SEC:
        return cached[1]

    inflight = _ACCESS_INFLIGHT.get(cache_key)
    if inflight is None:
        inflight = asyncio.create_task(
            _fetch_live_access_state(cache_key, user_id, session_id, fallback_role)
        )
        _ACCESS_INFLIGHT[cache_key] = inflight
        inflight.add_done_callback(lambda _: _ACCESS_INFLIGHT.pop(cache_key, None))

    return await inflight

def get_cors_headers(request: Request) -> dict:
    origin = request.headers.get("origin", "*")
    return {
        "Access-Control-Allow-Origin": origin if origin else "*",
        "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, PATCH, OPTIONS",
        "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, Origin, User-Agent, X-Requested-With, X-Internal-Service-Key, X-Refresh-Token",
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Max-Age": "86400",
    }

@app.middleware("http")
async def gateway_auth_and_proxy_middleware(request: Request, call_next):
    # 1. Handle CORS preflight OPTIONS requests immediately
    if request.method == "OPTIONS":
        return Response(status_code=204, headers=get_cors_headers(request))

    path = request.url.path

    # Let native gateway health check or docs pass directly
    if path == "/health":
        return JSONResponse({"status": "ok", "service": "api-gateway"}, headers=get_cors_headers(request))

    # 2. Block direct external access to internal inter-service endpoints (BR-09, NFR-06)
    if "/internal/" in path:
        return JSONResponse(
            status_code=403,
            content={"success": False, "error": {"code": "FORBIDDEN", "message": "Không có quyền truy cập endpoint nội bộ từ bên ngoài"}},
            headers=get_cors_headers(request),
        )

    # Check which service this request targets
    target_base = None
    for prefix, base_url in SERVICE_ROUTES.items():
        if path.startswith(prefix):
            target_base = base_url
            break

    is_gateway_admin_route = path.startswith("/api/admin/")

    if not target_base and not is_gateway_admin_route:
        resp = await call_next(request)
        for k, v in get_cors_headers(request).items():
            resp.headers[k] = v
        return resp

    # Authentication validation
    is_public = any(path.startswith(pub) for pub in PUBLIC_PREFIXES)
    injected_headers = {
        "X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY,
    }

    if not is_public:
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": {"code": "UNAUTHORIZED", "message": "Yêu cầu Bearer Token xác thực"}},
                headers=get_cors_headers(request),
            )
        token = auth_header.split(" ")[1]
        try:
            claims = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
            if claims.get("type") != "access":
                return JSONResponse(
                    status_code=401,
                    content={"success": False, "error": {"code": "INVALID_TOKEN", "message": "Token không phải Access Token"}},
                    headers=get_cors_headers(request),
                )

            live_state = await verify_live_access_state(
                user_id=claims["sub"],
                session_id=claims.get("sid"),
                fallback_role=claims.get("role", "USER"),
            )
            if not live_state.get("valid", True):
                err_code = live_state.get("code", "SESSION_REVOKED")
                err_status = 403 if err_code == "ACCOUNT_LOCKED" else 401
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
            if ("/admin" in path) and user_role != "ADMIN":
                return JSONResponse(
                    status_code=403,
                    content={"success": False, "error": {"code": "FORBIDDEN", "message": "Chỉ Quản trị viên (ADMIN) mới có quyền truy cập khu vực này"}},
                    headers=get_cors_headers(request),
                )
            request.state.user_claims = {
                "sub": claims["sub"],
                "role": user_role,
                "email": claims.get("email", ""),
            }
            injected_headers["X-User-Id"] = claims["sub"]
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

    # Forward to target microservice
    target_url = f"{target_base}{path}"
    try:
        resp = await forward_request(target_url, request, injected_headers)
        if request.method in ("POST", "PUT", "DELETE") and (
            path.startswith("/api/auth/logout")
            or path.startswith("/api/auth/sessions")
            or path.startswith("/api/auth/admin/users")
        ):
            _ACCESS_STATE_CACHE.clear()
        for k, v in get_cors_headers(request).items():
            resp.headers[k] = v
        return resp
    except httpx.ConnectError:
        return JSONResponse(
            status_code=503,
            content={"success": False, "error": {"code": "SERVICE_UNAVAILABLE", "message": f"Dịch vụ đích tại {target_base} tạm thời không phản hồi"}},
            headers=get_cors_headers(request),
        )
    except Exception as e:
        logger.error(f"Error forwarding to {target_url}: {e}")
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": {"code": "GATEWAY_ERROR", "message": str(e)}},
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
        except Exception:
            pass
        return fallback

    auth_stats, adoption_stats, category_stats, storage_stats, recent_broadcasts = await asyncio.gather(
        fetch_internal_data(f"{settings.AUTH_SERVICE_URL}/api/auth/internal/stats", {}),
        fetch_internal_data(f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/stats", {}),
        fetch_internal_data(f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/stats", {}),
        fetch_internal_data(f"{settings.ATTACHMENT_SERVICE_URL}/api/attachments/internal/stats", {}),
        fetch_internal_data(f"{settings.NOTIFICATION_SERVICE_URL}/api/notifications/internal/broadcasts?limit=5", []),
    )

    return {
        "success": True,
        "data": {
            "users": auth_stats,
            "adoption": adoption_stats,
            "categories": category_stats,
            "storage": storage_stats,
            "recent_broadcasts": recent_broadcasts,
        },
    }

@app.post("/api/admin/jobs/execute-recurring")
async def admin_trigger_recurring_sweep(request: Request):
    internal_headers = {"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY}
    claims = getattr(request.state, "user_claims", {}) or {}
    ip = request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or (
        request.client.host if request.client else "127.0.0.1"
    )

    client = get_http_client()
    resp = await client.post(
        f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/recurring/execute-due",
        headers=internal_headers,
        timeout=10.0,
    )
    data = resp.json().get("data", {}) if resp.status_code == 200 else {}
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
    except Exception:
        pass

    return {
        "success": True,
        "data": data,
        "message": f"Đã quét và tạo {executed_count} giao dịch định kỳ đến hạn",
    }

# Proxy WebSocket connections directly to notification-service
@app.websocket("/ws")
@app.websocket("/api/notifications/ws")
async def websocket_proxy(client_ws: WebSocket):
    token = client_ws.query_params.get("token")
    if not token:
        await client_ws.close(code=1008)
        return

    try:
        claims = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        if claims.get("type") != "access":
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

    # Connect to notification service backend websocket
    backend_url = settings.NOTIFICATION_SERVICE_URL.replace("http://", "ws://").replace("https://", "wss://")
    target_ws_url = f"{backend_url}/ws?token={token}"

    try:
        async with websockets.connect(target_ws_url) as server_ws:
            async def client_to_server():
                try:
                    while True:
                        msg = await client_ws.receive_text()
                        await server_ws.send(msg)
                except Exception:
                    pass

            async def server_to_client():
                try:
                    while True:
                        msg = await server_ws.recv()
                        await client_ws.send_text(msg)
                except Exception:
                    pass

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
                        except Exception:
                            pass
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
        except Exception:
            pass
