import logging
from typing import Optional
from fastapi import Depends, FastAPI, Request, HTTPException, status, WebSocket, WebSocketDisconnect, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from datetime import datetime, timedelta, timezone
import jwt
import httpx
import websockets

from app.config import settings
from app.forwarder import forward_request
from app.cache import is_session_revoked, is_session_cached_active, cache_active_session

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s")
logger = logging.getLogger("api-gateway")

app = FastAPI(
    title="FINPULSE API Gateway",
    version="1.0.0",
    description="Cổng API tập trung điều phối toàn bộ cụm Vi dịch vụ FINPULSE",
)

Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(app, include_in_schema=False)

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
}

def get_cors_headers(request: Request) -> dict:
    origin = request.headers.get("origin", "*")
    return {
        "Access-Control-Allow-Origin": origin if origin else "*",
        "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, PATCH, OPTIONS",
        "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, Origin, User-Agent, X-Requested-With, X-Internal-Service-Key, Idempotency-Key",
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Max-Age": "86400",
    }

def decode_access_token(token: str) -> dict:
    claims = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    if claims.get("type") != "access" or not claims.get("sub"):
        raise jwt.InvalidTokenError("Access token required")
    return claims

def decode_monitoring_session(token: str) -> dict:
    claims = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    if claims.get("type") != "monitoring" or claims.get("role") != "ADMIN" or not claims.get("sub"):
        raise jwt.InvalidTokenError("Administrator monitoring session required")
    return claims

async def verify_active_session(claims: dict) -> bool:
    session_id = claims.get("sid")
    user_id = claims.get("sub")
    if not session_id or not user_id:
        return False

    if await is_session_revoked(session_id):
        return False
    if await is_session_cached_active(session_id):
        return True

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/sessions/{session_id}/active",
                params={"user_id": user_id},
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
            )
    except httpx.RequestError as exc:
        logger.error("Session validation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to verify login session",
        ) from exc

    if response.status_code == status.HTTP_404_NOT_FOUND:
        return False
    if response.status_code != status.HTTP_200_OK:
        logger.error("Session validation returned status %s", response.status_code)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to verify login session",
        )

    try:
        body = response.json()
    except ValueError as exc:
        logger.error("Session validation returned invalid JSON")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to verify login session",
        ) from exc

    data = body.get("data") if isinstance(body, dict) else None
    is_active = isinstance(data, dict) and data.get("active") is True
    if is_active:
        await cache_active_session(session_id, ttl_seconds=60)
    return is_active

async def require_admin(request: Request) -> dict:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer access token required")

    try:
        claims = decode_access_token(auth_header.split(" ", 1)[1])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Access token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token") from exc

    if claims.get("role") != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator role required")

    if not await verify_active_session(claims):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Login session is no longer active")

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/users/{claims['sub']}",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
            )
    except httpx.RequestError as exc:
        logger.error("Admin authorization check failed: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Unable to verify administrator account") from exc

    if response.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator account is unavailable")
    if response.status_code != status.HTTP_200_OK:
        logger.error("Admin authorization lookup returned status %s", response.status_code)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Unable to verify administrator account")

    try:
        body = response.json()
    except ValueError as exc:
        logger.error("Admin authorization lookup returned invalid JSON")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Unable to verify administrator account") from exc

    if not isinstance(body, dict):
        logger.error("Admin authorization lookup returned an unexpected response")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Unable to verify administrator account")

    user = body.get("data")
    if not isinstance(user, dict) or user.get("status") != "ACTIVE" or user.get("role") != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator role required")

    return claims

async def require_monitoring_session(request: Request) -> dict:
    token = request.cookies.get("finpulse_monitoring")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Administrator monitoring session required")
    try:
        return decode_monitoring_session(token)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Monitoring session expired") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid monitoring session") from exc

@app.middleware("http")
async def gateway_auth_and_proxy_middleware(request: Request, call_next):
    # 1. Handle CORS preflight OPTIONS requests immediately
    if request.method == "OPTIONS":
        return Response(status_code=204, headers=get_cors_headers(request))

    path = request.url.path

    if path == "/metrics":
        if request.headers.get("Authorization") != f"Bearer {settings.INTERNAL_SERVICE_KEY}":
            return JSONResponse(status_code=404, content={"detail": "Not found"})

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
            claims = decode_access_token(token)
            injected_headers["X-User-Id"] = claims["sub"]
            injected_headers["X-User-Role"] = claims.get("role", "USER")
            injected_headers["X-User-Email"] = claims.get("email", "")
        except jwt.ExpiredSignatureError:
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": {"code": "TOKEN_EXPIRED", "message": "Access Token đã hết hạn"}},
                headers=get_cors_headers(request),
            )
        except jwt.InvalidTokenError:
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": {"code": "INVALID_TOKEN", "message": "Access Token không hợp lệ"}},
                headers=get_cors_headers(request),
            )
        except Exception:
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": {"code": "INVALID_TOKEN", "message": "Token không hợp lệ"}},
                headers=get_cors_headers(request),
            )

        try:
            session_active = await verify_active_session(claims)
        except HTTPException as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"success": False, "error": {"code": "SESSION_VALIDATION_UNAVAILABLE", "message": exc.detail}},
                headers=get_cors_headers(request),
            )
        if not session_active:
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": {"code": "SESSION_REVOKED", "message": "Phiên đăng nhập đã bị thu hồi"}},
                headers=get_cors_headers(request),
            )

    # Forward to target microservice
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

@app.get("/api/admin/access")
async def verify_admin_access(claims: dict = Depends(require_admin)):
    return {"success": True, "data": {"role": claims["role"]}}

@app.post("/api/admin/monitoring/session")
async def create_monitoring_session(
    request: Request,
    response: Response,
    claims: dict = Depends(require_admin),
):
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    session_token = jwt.encode(
        {
            "sub": claims["sub"],
            "email": claims.get("email", ""),
            "role": "ADMIN",
            "type": "monitoring",
            "exp": expires_at,
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    response.set_cookie(
        key="finpulse_monitoring",
        value=session_token,
        max_age=300,
        httponly=True,
        secure=settings.MONITORING_COOKIE_SECURE,
        samesite="strict",
        path="/monitoring",
    )
    return {"success": True, "data": {"expires_in": 300}}

@app.api_route(
    "/monitoring",
    methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)
@app.api_route(
    "/monitoring/{grafana_path:path}",
    methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)
async def grafana_proxy(
    request: Request,
    claims: dict = Depends(require_monitoring_session),
):
    upstream_path = request.url.path
    if upstream_path == "/monitoring":
        upstream_path = "/monitoring/"
    headers = {
        "X-WEBAUTH-USER": claims["sub"],
        "X-WEBAUTH-NAME": claims["sub"],
        "X-WEBAUTH-EMAIL": claims.get("email", ""),
        "X-WEBAUTH-ROLE": "Admin",
    }
    for header in ("accept", "content-type"):
        if value := request.headers.get(header):
            headers[header] = value

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            upstream = await client.request(
                request.method,
                f"{settings.GRAFANA_URL.rstrip('/')}{upstream_path}",
                params=request.query_params,
                content=await request.body(),
                headers=headers,
            )
    except httpx.RequestError as exc:
        logger.error("Grafana proxy request failed: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Monitoring service unavailable") from exc

    response_headers = {
        name: upstream.headers[name]
        for name in ("content-type", "cache-control", "location")
        if name in upstream.headers
    }
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=response_headers,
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
        claims = decode_access_token(token)
    except Exception:
        await client_ws.close(code=1008)
        return

    try:
        if not await verify_active_session(claims):
            await client_ws.close(code=1008)
            return
    except HTTPException:
        await client_ws.close(code=1013)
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
