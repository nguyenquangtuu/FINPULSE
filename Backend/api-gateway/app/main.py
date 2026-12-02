import time
import logging
from collections import deque
from contextlib import asynccontextmanager
from typing import Dict, Deque, List
from fastapi import FastAPI, Request, WebSocket, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import jwt
import httpx
import websockets

from app.config import settings
from app.forwarder import forward_request, init_proxy_client, close_proxy_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s")
logger = logging.getLogger("api-gateway")


class _SlidingWindowRateLimiter:
    """Lightweight in-memory sliding-window rate limiter per client key and route bucket."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = {}

    def allow(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        dq = self._hits.get(key)
        if dq is None:
            dq = deque()
            self._hits[key] = dq
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= limit:
            retry_after = max(1, int(window_seconds - (now - dq[0])) + 1)
            return False, retry_after
        dq.append(now)
        return True, 0


rate_limiter = _SlidingWindowRateLimiter()


def _parse_cors_origins() -> List[str]:
    raw = (settings.CORS_ORIGINS or "*").strip()
    if raw == "*":
        return ["*"]
    return [o.strip() for o in raw.split(",") if o.strip()]


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_proxy_client()
    yield
    await close_proxy_client()


app = FastAPI(
    title="FINPULSE API Gateway",
    version="1.0.0",
    description="Cổng API tập trung điều phối toàn bộ cụm Vi dịch vụ FINPULSE",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PUBLIC_PREFIXES = (
    "/api/auth/register-request",
    "/api/auth/login-request",
    "/api/auth/verify-otp",
    "/api/auth/refresh-token",
    "/api/auth/demo-login",
    "/api/bankhub/webhooks/",
    "/health",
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
    "/api/bankhub": settings.BANKHUB_SERVICE_URL,
}

def get_cors_headers(request: Request) -> dict:
    allowed = _parse_cors_origins()
    origin = request.headers.get("origin", "")
    if "*" in allowed:
        allow_origin = origin if origin else "*"
    elif origin in allowed:
        allow_origin = origin
    else:
        allow_origin = allowed[0] if allowed else "*"
    return {
        "Access-Control-Allow-Origin": allow_origin,
        "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, PATCH, OPTIONS",
        "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, Origin, User-Agent, X-Requested-With, X-Internal-Service-Key, Idempotency-Key",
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

    if not target_base:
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
            injected_headers["X-User-Id"] = claims["sub"]
            injected_headers["X-User-Role"] = claims.get("role", "USER")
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

    # Forward to target microservice (with sliding-window rate limit)
    client_ip = request.client.host if request.client else "unknown"
    actor_key = injected_headers.get("X-User-Id") or client_ip
    if path.startswith("/api/auth"):
        bucket, limit = f"auth:{client_ip}", settings.RATE_LIMIT_AUTH_PER_MIN
    elif path.startswith("/api/bankhub/webhooks"):
        bucket, limit = f"webhook:{client_ip}", settings.RATE_LIMIT_WEBHOOK_PER_MIN
    else:
        bucket, limit = f"api:{actor_key}", settings.RATE_LIMIT_API_PER_MIN

    allowed_req, retry_after = rate_limiter.allow(bucket, limit)
    if not allowed_req:
        headers = get_cors_headers(request)
        headers["Retry-After"] = str(retry_after)
        return JSONResponse(
            status_code=429,
            content={"success": False, "error": {"code": "RATE_LIMIT_EXCEEDED", "message": "Quá nhiều yêu cầu, vui lòng thử lại sau"}},
            headers=headers,
        )

    target_url = f"{target_base}{path}"
    try:
        resp = await forward_request(target_url, request, injected_headers)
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

# Proxy WebSocket connections directly to notification-service
@app.websocket("/ws")
@app.websocket("/api/notifications/ws")
async def websocket_proxy(client_ws: WebSocket):
    token = client_ws.query_params.get("token")
    if not token:
        await client_ws.close(code=1008)
        return

    # Verify token
    try:
        jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except Exception:
        await client_ws.close(code=1008)
        return

    await client_ws.accept()

    # Connect to notification service backend websocket
    backend_url = settings.NOTIFICATION_SERVICE_URL.replace("http://", "ws://").replace("https://", "wss://")
    target_ws_url = f"{backend_url}/ws?token={token}"

    try:
        async with websockets.connect(target_ws_url) as server_ws:
            import asyncio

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

            await asyncio.gather(client_to_server(), server_to_client())
    except Exception as e:
        logger.warning(f"WebSocket proxy disconnected: {e}")
    finally:
        try:
            await client_ws.close()
        except Exception:
            pass
