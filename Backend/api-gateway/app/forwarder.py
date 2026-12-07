import logging
import httpx
from fastapi import Request, Response
from fastapi.responses import StreamingResponse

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
    Streams large request uploads and binary exports so large files never buffer whole payloads in Gateway RAM.
    """
    client = get_http_client()
    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in EXCLUDED_HEADERS and k.lower() not in STRIPPED_INCOMING_HEADERS
    }
    headers.update(injected_headers)

    content_type_in = (request.headers.get("content-type") or "").lower()
    is_multipart_upload = "multipart/form-data" in content_type_in

    if is_multipart_upload:
        if "content-length" in request.headers:
            headers["content-length"] = request.headers["content-length"]
        req = client.build_request(
            method=request.method,
            url=target_url,
            headers=headers,
            params=list(request.query_params.multi_items()),
            content=request.stream(),
        )
    else:
        body = await request.body()
        req = client.build_request(
            method=request.method,
            url=target_url,
            headers=headers,
            params=list(request.query_params.multi_items()),
            content=body,
        )

    resp = await client.send(req, stream=True)

    response_headers = [
        (k, v)
        for k, v in resp.headers.multi_items()
        if k.lower() not in EXCLUDED_HEADERS
    ]

    resp_ct = (resp.headers.get("content-type") or "").lower()
    is_binary_stream = (
        "application/pdf" in resp_ct
        or "spreadsheetml" in resp_ct
        or "text/csv" in resp_ct
        or "octet-stream" in resp_ct
        or resp.headers.get("content-disposition", "").startswith("attachment")
    )

    if is_binary_stream:
        async def _iter_downstream():
            try:
                async for chunk in resp.aiter_raw():
                    yield chunk
            finally:
                await resp.aclose()

        raw_res = StreamingResponse(
            _iter_downstream(),
            status_code=resp.status_code,
            media_type=resp.headers.get("content-type"),
        )
        raw_res.raw_headers.extend(
            (k.encode("latin-1"), v.encode("latin-1")) for k, v in response_headers
        )
        return raw_res

    try:
        payload_bytes = await resp.aread()
    finally:
        await resp.aclose()

    out = Response(
        content=payload_bytes,
        status_code=resp.status_code,
        media_type=resp.headers.get("content-type"),
    )
    out.raw_headers.extend(
        (k.encode("latin-1"), v.encode("latin-1")) for k, v in response_headers
    )
    return out
