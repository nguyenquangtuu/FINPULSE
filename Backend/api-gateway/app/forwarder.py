import logging
import httpx
from fastapi import Request, Response

logger = logging.getLogger("api-gateway.forwarder")

EXCLUDED_HEADERS = {
    "content-length",
    "content-encoding",
    "transfer-encoding",
    "connection",
    "host",
}

STRIPPED_INCOMING_HEADERS = {
    "x-user-id",
    "x-user-role",
    "x-user-email",
    "x-internal-service-key",
}

_shared_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=4.0),
            limits=httpx.Limits(
                max_connections=150,
                max_keepalive_connections=50,
                keepalive_expiry=60.0,
            ),
        )
    return _shared_client


async def close_http_client():
    global _shared_client
    if _shared_client is not None and not _shared_client.is_closed:
        await _shared_client.aclose()
    _shared_client = None


async def forward_request(target_url: str, request: Request, injected_headers: dict) -> Response:
    """
    Forwards incoming HTTP request to destination downstream microservice over persistent Keep-Alive pool.
    """
    client = get_http_client()
    # Prepare headers (strip any client-spoofed internal/identity headers case-insensitively)
    headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in EXCLUDED_HEADERS and k.lower() not in STRIPPED_INCOMING_HEADERS
    }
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
