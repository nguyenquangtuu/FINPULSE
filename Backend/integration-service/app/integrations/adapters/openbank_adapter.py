from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.core.errors import AppError
from app.integrations.adapters.base import (
    BaseProviderAdapter,
    CanonicalSyncItem,
    VerifiedLinkProfile,
    register_adapter,
)


@register_adapter("OPENBANKING_DRIVER")
class OpenBankTokenAdapter(BaseProviderAdapter):
    """Concrete Adapter for NAPAS OpenBanking Direct (:9104) using Partner Key + Encrypted Account Token."""

    driver_key = "OPENBANK_TOKEN_ADAPTER"
    display_name = "NAPAS OpenBanking Direct — Partner Key & Account Token (:9104)"
    protocol_label = "Partner-Key + Account-Token"
    is_implemented = True
    sample_hints = [
        {"provider_code": "MB", "code": "0987654321", "label": "MBBank — NGUYEN MINH QUAN (18.540.000đ)"},
        {"provider_code": "VCB", "code": "0071001234567", "label": "Vietcombank — NGUYEN MINH QUAN (42.300.000đ)"},
        {"provider_code": "ACB", "code": "16888999", "label": "ACB — NGUYEN MINH QUAN (9.200.000đ)"},
    ]

    def _resolve_base_url(self, app_record: Dict[str, Any]) -> str:
        pub = app_record.get("public_config") or {}
        url = str(pub.get("base_url") or "http://mock-providers:9104").rstrip("/")
        if any(legacy in url for legacy in ("sandbox.openbanking.vn", "test-payment.momo.vn", "sb-openapi.zalopay.vn")):
            return "http://mock-providers:9104"
        return url

    def _resolve_partner_key(self, app_secrets: Dict[str, str]) -> str:
        return (
            app_secrets.get("client_secret")
            or app_secrets.get("secret_key")
            or app_secrets.get("key1")
            or "openbank_partner_secret_2026"
        )

    async def _exchange_verify_link(
        self,
        http_client: Any,
        base_url: str,
        partner_key: str,
        provider_code: str,
        account_number: str,
        provider_label: str,
    ) -> Dict[str, Any]:
        resp = await self.safe_request(
            http_client,
            "POST",
            f"{base_url}/api/v2/accounts/verify-link",
            provider_label=provider_label,
            headers={"X-Partner-Key": partner_key},
            json={"provider_code": provider_code, "account_number": account_number},
        )
        if resp.status_code == 404:
            raise AppError(
                "OPENBANK_ACCOUNT_NOT_FOUND",
                f"Không tìm thấy số tài khoản/ví '{account_number}' tại {provider_code} trên cổng kết nối. Hãy chọn gợi ý mẫu bên dưới để thử nghiệm.",
                status_code=404,
            )
        if resp.status_code >= 400:
            raise AppError(
                "OPENBANK_VERIFY_FAILED",
                f"Xác thực liên kết tài khoản {provider_code} thất bại (HTTP {resp.status_code})",
                status_code=502,
            )
        return resp.json()

    async def verify_on_link(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        provider_code: Optional[str],
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> VerifiedLinkProfile:
        acc_num = self.normalize_raw_identifier(raw_identifier, app_record)
        pcode = (provider_code or "MB").strip().upper()
        base_url = self._resolve_base_url(app_record)
        partner_key = self._resolve_partner_key(app_secrets)
        data = await self._exchange_verify_link(
            http_client=http_client,
            base_url=base_url,
            partner_key=partner_key,
            provider_code=pcode,
            account_number=acc_num,
            provider_label=app_record.get("name") or pcode,
        )
        holder = data.get("account_holder") or (metadata or {}).get("account_holder") or ""
        bal = Decimal(str(data.get("balance") or 0))
        acct_token = data.get("account_access_token") or ""
        return VerifiedLinkProfile(
            normalized_identifier=acc_num,
            holder_name=holder,
            detail_text=f"{data.get('provider_name') or pcode} • Số dư thực tế: {int(bal):,}đ",
            actual_balance=bal,
            credentials_to_encrypt={"account_access_token": acct_token} if acct_token else {},
            extra_metadata={
                "account_holder": holder,
                "provider_name": data.get("provider_name") or pcode,
                "verified_balance": float(bal),
                "currency": data.get("currency") or "VND",
                "protocol": self.protocol_label,
            },
        )

    async def pull_sync_data(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        connection: Dict[str, Any],
        app_secrets: Dict[str, str],
        connection_credentials: Dict[str, str],
    ) -> List[CanonicalSyncItem]:
        base_url = self._resolve_base_url(app_record)
        pcode = (connection.get("provider_code") or "MB").strip().upper()
        acc_num = connection["account_identifier"].strip()
        provider_label = app_record.get("name") or pcode

        acct_tok = (connection_credentials or {}).get("account_access_token")
        if not acct_tok:
            verified = await self._exchange_verify_link(
                http_client=http_client,
                base_url=base_url,
                partner_key=self._resolve_partner_key(app_secrets),
                provider_code=pcode,
                account_number=acc_num,
                provider_label=provider_label,
            )
            acct_tok = verified.get("account_access_token")

        resp = await self.safe_request(
            http_client,
            "GET",
            f"{base_url}/api/v2/accounts/transactions",
            provider_label=provider_label,
            headers={"X-Account-Token": acct_tok or ""},
        )
        if resp.status_code in (401, 403):
            verified = await self._exchange_verify_link(
                http_client=http_client,
                base_url=base_url,
                partner_key=self._resolve_partner_key(app_secrets),
                provider_code=pcode,
                account_number=acc_num,
                provider_label=provider_label,
            )
            acct_tok = verified.get("account_access_token")
            resp = await self.safe_request(
                http_client,
                "GET",
                f"{base_url}/api/v2/accounts/transactions",
                provider_label=provider_label,
                headers={"X-Account-Token": acct_tok or ""},
            )
        if resp.status_code >= 400:
            raise AppError(
                "OPENBANK_TX_FAILED",
                f"Không thể tải sao kê giao dịch từ {provider_label} (HTTP {resp.status_code})",
                status_code=502,
            )

        payload = resp.json()
        live_balance = payload.get("balance")
        items: List[CanonicalSyncItem] = []
        for tx in payload.get("transactions") or []:
            tx_type = "INCOME" if str(tx.get("type") or "").upper() == "INCOME" else "EXPENSE"
            enriched_raw = dict(tx)
            if live_balance is not None:
                enriched_raw["_account_live_balance"] = float(live_balance)
            items.append(
                CanonicalSyncItem(
                    external_item_id=str(tx.get("tx_id")),
                    item_kind="TRANSACTION",
                    tx_type=tx_type,
                    title=str(tx.get("content") or f"Giao dịch {pcode}"),
                    period_label=tx_type,
                    amount=Decimal(str(tx.get("amount") or 0)),
                    item_status=tx_type,
                    occurred_or_due_at=tx.get("occurred_at"),
                    raw_payload=enriched_raw,
                )
            )
        return items


@register_adapter("EWALLET_DRIVER")
class EWalletTokenAdapter(OpenBankTokenAdapter):
    """Concrete Adapter for MoMo & ZaloPay E-Wallet Accounts (:9104)."""

    driver_key = "EWALLET_TOKEN_ADAPTER"
    display_name = "Ví điện tử (MoMo / ZaloPay) — Partner Key & Account Token (:9104)"
    protocol_label = "E-Wallet Account Token"
    is_implemented = True
    sample_hints = [
        {"provider_code": "MOMO", "code": "0901234567", "label": "Ví MoMo — Nguyễn Minh Quân (1.650.000đ)"},
        {"provider_code": "ZALOPAY", "code": "0912345678", "label": "Ví ZaloPay — Nguyễn Minh Quân (890.000đ)"},
    ]
