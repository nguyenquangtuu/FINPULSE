import time
import base64
import asyncio
import logging
from typing import Optional, Dict, Any, List
import httpx
from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("bankhub-service.sepay_client")


class SepayBankHubClient:
    """HTTP client for SePay Bank Hub REST APIs with automatic OAuth2 token caching."""

    def __init__(self):
        self._access_token: Optional[str] = None
        self._expires_at: float = 0.0
        self._token_lock = asyncio.Lock()
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(20.0, connect=5.0),
                limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def _get_access_token(
        self, force_refresh: bool = False, failed_token: Optional[str] = None
    ) -> str:
        if not force_refresh and self._access_token and time.time() < (self._expires_at - 30):
            return self._access_token

        async with self._token_lock:
            if (
                not force_refresh
                and self._access_token
                and time.time() < (self._expires_at - 30)
            ):
                return self._access_token
            if (
                force_refresh
                and failed_token is not None
                and self._access_token
                and self._access_token != failed_token
                and time.time() < (self._expires_at - 30)
            ):
                return self._access_token

            if not settings.SEPAY_CLIENT_ID or not settings.SEPAY_CLIENT_SECRET:
                raise AppError("SEPAY_CONFIG_MISSING", "Thiếu SEPAY_CLIENT_ID hoặc SEPAY_CLIENT_SECRET", status_code=500)

            creds = f"{settings.SEPAY_CLIENT_ID}:{settings.SEPAY_CLIENT_SECRET}".encode("utf-8")
            basic_header = base64.b64encode(creds).decode("ascii")
            client = self._get_client()

            last_exc: Optional[Exception] = None
            for attempt in range(3):
                try:
                    resp = await client.post(
                        f"{settings.SEPAY_BASE_URL.rstrip('/')}/token",
                        headers={
                            "Authorization": f"Basic {basic_header}",
                            "Content-Type": "application/x-www-form-urlencoded",
                            "Accept": "application/json",
                        },
                        timeout=15.0,
                    )
                    if resp.status_code >= 500 and attempt < 2:
                        await asyncio.sleep(0.3 * (attempt + 1))
                        continue
                    if resp.status_code >= 400:
                        logger.error(f"SePay /token error ({resp.status_code}): {resp.text}")
                        raise AppError("SEPAY_AUTH_FAILED", "Không thể xác thực với SePay Bank Hub API", status_code=502)

                    body = resp.json()
                    data = body.get("data") or body
                    token = data.get("access_token")
                    expires_in = int(data.get("expires_in", 3600))
                    if not token:
                        raise AppError("SEPAY_AUTH_FAILED", "SePay không trả về access_token hợp lệ", status_code=502)

                    self._access_token = token
                    self._expires_at = time.time() + expires_in
                    return token
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_exc = exc
                    if attempt < 2:
                        await asyncio.sleep(0.3 * (attempt + 1))
                        continue
                    logger.error(f"SePay /token transport error: {exc}")
                    raise AppError("SEPAY_AUTH_FAILED", "Mất kết nối tới máy chủ xác thực SePay", status_code=502) from last_exc

    async def _request(self, method: str, path: str, **kwargs) -> Dict[str, Any]:
        token = await self._get_access_token()
        url = f"{settings.SEPAY_BASE_URL.rstrip('/')}/{path.lstrip('/')}"
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {token}"
        headers.setdefault("Accept", "application/json")
        client = self._get_client()
        max_attempts = 3 if method.upper() == "GET" else 1

        resp: Optional[httpx.Response] = None
        for attempt in range(max_attempts):
            try:
                resp = await client.request(method, url, headers=headers, **kwargs)
                if resp.status_code == 401:
                    token = await self._get_access_token(force_refresh=True, failed_token=token)
                    headers["Authorization"] = f"Bearer {token}"
                    resp = await client.request(method, url, headers=headers, **kwargs)
                if resp.status_code >= 500 and attempt < max_attempts - 1:
                    await asyncio.sleep(0.3 * (attempt + 1))
                    continue
                break
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if attempt < max_attempts - 1:
                    await asyncio.sleep(0.3 * (attempt + 1))
                    continue
                logger.error(f"SePay API {method} {path} network error: {exc}")
                raise AppError("SEPAY_NETWORK_ERROR", "Không thể kết nối tới SePay Bank Hub API", status_code=502)

        assert resp is not None
        if resp.status_code >= 400:
            logger.error(f"SePay API {method} {path} failed ({resp.status_code}): {resp.text[:500]}")
            if resp.status_code == 403 and "cloudflare" in resp.text.lower():
                raise AppError(
                    "SEPAY_CLOUDFLARE_BLOCKED",
                    "Máy chủ SePay Sandbox (bankhub-api-sandbox.sepay.vn) đang chặn request từ server bằng thử thách Cloudflare (403). Vui lòng liên hệ SePay hỗ trợ whitelist IP hoặc kiểm tra cấu hình Merchant.",
                    status_code=502,
                )
            raise AppError(
                "SEPAY_API_ERROR",
                f"Lỗi giao tiếp SePay Bank Hub ({resp.status_code})",
                status_code=502,
            )
        return resp.json()

    async def create_company(self, full_name: str) -> Dict[str, Any]:
        body = await self._request(
            "POST",
            "/company/create",
            json={"full_name": full_name, "status": "Active"},
        )
        return body.get("data") or body

    async def create_link_token(
        self,
        company_xid: str,
        purpose: str = "LINK_BANK_ACCOUNT",
        redirect_uri: Optional[str] = None,
        bank_account_xid: Optional[str] = None,
    ) -> Dict[str, Any]:
        effective_redirect = (redirect_uri or settings.SEPAY_REDIRECT_URI or "").strip()
        payload: Dict[str, Any] = {
            "company_xid": company_xid,
            "purpose": purpose,
            "is_mobile_app": 0,
            "language": "vi",
        }
        # Cloudflare WAF on SePay Sandbox blocks http://localhost in JSON body as SSRF
        if effective_redirect and "localhost" not in effective_redirect and "127.0.0.1" not in effective_redirect:
            payload["completion_redirect_uri"] = effective_redirect
        if bank_account_xid:
            payload["bank_account_xid"] = bank_account_xid
        body = await self._request("POST", "/link-token/create", json=payload)
        return body.get("data") or body

    async def list_bank_accounts(self, company_xid: str, page: int = 1, per_page: int = 50) -> List[Dict[str, Any]]:
        body = await self._request(
            "GET",
            "/bank-account",
            params={"company_xid": company_xid, "page": page, "per_page": per_page},
        )
        data = body.get("data")
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return data.get("items") or data.get("bank_accounts") or []
        return body.get("items") or []

    async def list_transactions(
        self,
        company_xid: str,
        bank_account_xid: Optional[str] = None,
        from_date: Optional[str] = None,
        page: int = 1,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {
            "company_xid": company_xid,
            "page": page,
            "per_page": limit,
        }
        if bank_account_xid:
            params["bank_account_xid"] = bank_account_xid
        if from_date:
            params["start_transaction_date"] = from_date

        body = await self._request("GET", "/transaction", params=params)
        data = body.get("data")
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return data.get("items") or data.get("transactions") or []
        return body.get("items") or []

    async def setup_webhook(self, webhook_url: str, secret_key: str, allow_events: List[str]) -> Dict[str, Any]:
        body = await self._request(
            "POST",
            "/webhook",
            json={
                "webhook_url": webhook_url,
                "secret_key": secret_key,
                "allow_events": allow_events,
                "status": "Active",
            },
        )
        return body.get("data") or body

    async def create_sandbox_mock_transaction(
        self,
        bank_account_xid: str,
        transfer_type: str,
        amount: float,
        content: str,
    ) -> Dict[str, Any]:
        sepay_transfer_type = "credit" if transfer_type in ("in", "credit") else "debit"
        body = await self._request(
            "POST",
            "/transaction/create",
            json={
                "bank_account_xid": bank_account_xid,
                "transfer_type": sepay_transfer_type,
                "amount": amount,
                "transaction_content": content,
            },
        )
        return body.get("data") or body


sepay_client = SepayBankHubClient()
