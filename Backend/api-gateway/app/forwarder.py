import logging
from typing import Optional
import httpx
from fastapi import Request, Response

logger = logging.getLogger("api-gateway.forwarder")

EXCLUDED_HEADERS = {
    "content-length",
    "content-encoding",
    "transfer-encoding",
    "connection",
    "host",
    "x-user-id",
    "x-user-role",
    "x-user-email",
    "x-internal-service-key",
}

_proxy_client: Optional[httpx.AsyncClient] = None


def init_proxy_client() -> httpx.AsyncClient:
    """Initialize a shared pooled AsyncClient for gateway downstream forwarding."""
    global _proxy_client
    if _proxy_client is None or _proxy_client.is_closed:
        _proxy_client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=5.0),
            limits=httpx.Limits(max_connections=200, max_keepalive_connections=50),
        )
    return _proxy_client


async def close_proxy_client() -> None:
    """Close shared gateway AsyncClient on shutdown."""
    global _proxy_client
    if _proxy_client is not None and not _proxy_client.is_closed:
        await _proxy_client.aclose()
        _proxy_client = None


async def forward_request(target_url: str, request: Request, injected_headers: dict) -> Response:
    """Forward incoming HTTP request to destination downstream microservice via shared pool."""
    client = init_proxy_client()
    headers = {k: v for k, v in request.headers.items() if k.lower() not in EXCLUDED_HEADERS}
    headers.update(injected_headers)

    body = await request.body()
    resp = await client.request(
        method=request.method,
        url=target_url,
        headers=headers,
        params=dict(request.query_params),
        content=body,
    )

    response_headers = {
        k: v for k, v in resp.headers.items() if k.lower() not in EXCLUDED_HEADERS
    }

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=response_headers,
        media_type=resp.headers.get("content-type"),
    )
