from abc import ABC
import hashlib
import hmac
import time
from typing import Any, Dict, List
import xml.etree.ElementTree as ET

from app.core.errors import AppError
from app.core.masking import normalize_identifier


class BaseAppDriver(ABC):
    """Extensible Plug-and-Play Driver contract for Integration Apps.

    Translates each external provider's distinct protocol (HMAC, XML/API-Key, OAuth2, Partner Headers, Account Tokens)
    into a unified list of normalized synced items (`BILL` or `TRANSACTION`).
    """

    driver_key: str = "GENERIC_DRIVER"
    display_name: str = "Generic Integration Driver"

    async def validate_and_prepare_link(
        self,
        app_record: Dict[str, Any],
        provider_code: str | None,
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> Dict[str, Any]:
        normalized = normalize_identifier(raw_identifier, app_record.get("identifier_mask_mode", "LAST4"))
        if len(normalized) < 3:
            raise AppError(
                "INVALID_ACCOUNT_IDENTIFIER",
                "Số tài khoản hoặc mã định danh liên kết phải có ít nhất 3 ký tự hợp lệ",
                status_code=400,
            )
        return {
            "normalized_identifier": normalized,
            "metadata": metadata or {},
        }

    async def fetch_external_items(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        connection: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> List[Dict[str, Any]]:
        return []


class TdtuTuitionDriver(BaseAppDriver):
    driver_key = "TDTU_TUITION_DRIVER"
    display_name = "TDTU iBanking Tuition SOA (X-Partner-Id & X-Partner-Secret)"

    async def fetch_external_items(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        connection: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> List[Dict[str, Any]]:
        pub = app_record.get("public_config") or {}
        base_url = (pub.get("base_url") or "http://host.docker.internal:8877").rstrip("/")
        partner_id = app_secrets.get("partner_id") or "FINPULSE_PARTNER"
        partner_secret = app_secrets.get("partner_secret") or "tdtu_tuition_partner_secret_2026"
        mssv = connection["account_identifier"].strip().upper()

        resp = await http_client.get(
            f"{base_url}/api/tuitions/partner/students/{mssv}/bills",
            headers={
                "X-Partner-Id": partner_id,
                "X-Partner-Secret": partner_secret,
            },
            timeout=8.0,
        )
        if resp.status_code == 404:
            raise AppError("EXTERNAL_STUDENT_NOT_FOUND", f"Không tìm thấy MSSV {mssv} trên hệ thống Học phí TDTU", status_code=404)
        if resp.status_code >= 400:
            raise AppError("TDTU_PROVIDER_ERROR", f"Lỗi truy vấn API Học phí TDTU (HTTP {resp.status_code})", status_code=502)

        payload = resp.json().get("data") or {}
        student_name = payload.get("student_name") or mssv
        items: List[Dict[str, Any]] = []
        for b in payload.get("bills") or []:
            sem = b.get("semester") or ""
            tid = b.get("tuition_id") or sem
            items.append(
                {
                    "external_item_id": f"TDTU-{mssv}-{tid}",
                    "item_kind": "BILL",
                    "title": f"Học phí TDTU {sem} — {student_name} ({mssv})",
                    "period_label": sem,
                    "amount": float(b.get("amount") or 0),
                    "item_status": "PAID" if str(b.get("status", "")).upper() == "PAID" else "UNPAID",
                    "occurred_or_due_at": b.get("paid_at") or sem,
                    "raw_payload": b,
                }
            )
        return items


class UtilityBillerDriver(BaseAppDriver):
    driver_key = "BILLER_DRIVER"
    display_name = "Utility & Telecom Bill Checker (EVN HMAC / SAWACO XML / FPT OAuth2)"

    async def fetch_external_items(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        connection: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> List[Dict[str, Any]]:
        pub = app_record.get("public_config") or {}
        base_url = (pub.get("base_url") or "").rstrip("/")
        biller_type = str(pub.get("biller_type") or "").upper()
        ident = connection["account_identifier"].strip()
        if not base_url:
            return []

        # 1. EVN Power: HMAC-SHA256 Signature
        if biller_type == "ELECTRICITY" or app_record["app_id"] == "evn_electric":
            agency = app_secrets.get("agency_code") or "EVN_FINPULSE"
            sec = app_secrets.get("api_secret") or "evn_hmac_secret_2026"
            path = f"/api/v1/customers/{ident.upper()}/bills"
            ts = str(int(time.time()))
            sig = hmac.new(sec.encode("utf-8"), f"{agency}|{ts}|{path}".encode("utf-8"), hashlib.sha256).hexdigest()
            resp = await http_client.get(
                f"{base_url}{path}",
                headers={"X-EVN-Agency": agency, "X-EVN-Timestamp": ts, "X-EVN-Signature": sig},
                timeout=8.0,
            )
            if resp.status_code >= 400:
                raise AppError("EVN_SYNC_FAILED", f"Không thể lấy dữ liệu hóa đơn EVN ({resp.status_code})", status_code=502)
            data = resp.json()
            return [
                {
                    "external_item_id": str(b.get("bill_id") or f"EVN-{ident}-{b.get('period')}"),
                    "item_kind": "BILL",
                    "title": f"Tiền điện EVN kỳ {b.get('period')} ({b.get('kwh_used', 0)} kWh)",
                    "period_label": str(b.get("period") or ""),
                    "amount": float(b.get("amount") or 0),
                    "item_status": "PAID" if str(b.get("payment_status")).upper() == "PAID" else "UNPAID",
                    "occurred_or_due_at": b.get("paid_at") or b.get("due_date"),
                    "raw_payload": b,
                }
                for b in (data.get("bills") or [])
            ]

        # 2. SAWACO Water: API-Key + XML Parsing
        if biller_type == "WATER" or app_record["app_id"] == "sawaco_water":
            tok = app_secrets.get("api_token") or "sawaco_static_token_2026"
            resp = await http_client.get(
                f"{base_url}/api/v1/danh-bo/{ident}/hoa-don",
                headers={"X-Water-Api-Key": tok},
                timeout=8.0,
            )
            if resp.status_code >= 400:
                raise AppError("SAWACO_SYNC_FAILED", f"Không thể lấy hóa đơn nước SAWACO ({resp.status_code})", status_code=502)
            root = ET.fromstring(resp.text)
            items = []
            for hd in root.findall("./DanhSachHoaDon/HoaDon"):
                st_raw = (hd.findtext("TinhTrang") or "").upper()
                items.append(
                    {
                        "external_item_id": hd.findtext("MaHD") or f"SW-{ident}-{hd.findtext('Ky')}",
                        "item_kind": "BILL",
                        "title": f"Tiền nước SAWACO kỳ {hd.findtext('Ky')} ({hd.findtext('TieuThuM3') or 0} m³)",
                        "period_label": hd.findtext("Ky") or "",
                        "amount": float(hd.findtext("TongTien") or 0),
                        "item_status": "PAID" if st_raw in ("DA_THU", "PAID") else "UNPAID",
                        "occurred_or_due_at": hd.findtext("NgayThu") or hd.findtext("HanThanhToan"),
                        "raw_payload": {"xml_ma_hd": hd.findtext("MaHD"), "tinh_trang": st_raw},
                    }
                )
            return items

        # 3. FPT Telecom ISP: OAuth2 Client Credentials
        if biller_type == "INTERNET" or app_record["app_id"] == "fpt_internet":
            cid = app_secrets.get("client_id") or "fpt_finpulse_client"
            csec = app_secrets.get("telecom_api_key") or app_secrets.get("client_secret") or "fpt_oauth_secret_2026"
            tok_resp = await http_client.post(
                f"{base_url}/oauth/token",
                json={"client_id": cid, "client_secret": csec},
                timeout=8.0,
            )
            if tok_resp.status_code >= 400:
                raise AppError("FPT_OAUTH_FAILED", "Xác thực OAuth2 với nhà mạng thất bại", status_code=502)
            access_token = tok_resp.json().get("access_token")
            inv_resp = await http_client.get(
                f"{base_url}/api/v2/contracts/{ident.upper()}/invoices",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=8.0,
            )
            if inv_resp.status_code >= 400:
                raise AppError("FPT_SYNC_FAILED", f"Không tìm thấy hợp đồng Internet ({inv_resp.status_code})", status_code=502)
            data = inv_resp.json()
            return [
                {
                    "external_item_id": str(inv.get("invoice_no") or f"ISP-{ident}-{inv.get('billing_month')}"),
                    "item_kind": "BILL",
                    "title": f"Cước Internet {ident.upper()} kỳ {inv.get('billing_month')}",
                    "period_label": str(inv.get("billing_month") or ""),
                    "amount": float(inv.get("amount") or 0),
                    "item_status": "PAID" if str(inv.get("status")).upper() in ("PAID", "SETTLED") else "UNPAID",
                    "occurred_or_due_at": inv.get("settled_at") or inv.get("due_date"),
                    "raw_payload": inv,
                }
                for inv in (data.get("invoices") or [])
            ]

        return []


class OpenBankingDriver(BaseAppDriver):
    driver_key = "OPENBANKING_DRIVER"
    display_name = "NAPAS Open Banking Direct (Partner Key + Account Token)"

    async def fetch_external_items(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        connection: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> List[Dict[str, Any]]:
        pub = app_record.get("public_config") or {}
        base_url = (pub.get("base_url") or "").rstrip("/")
        if not base_url:
            return []
        partner_key = (
            app_secrets.get("client_secret")
            or app_secrets.get("secret_key")
            or app_secrets.get("key1")
            or "openbank_partner_secret_2026"
        )
        pcode = (connection.get("provider_code") or "MB").upper()
        acc_num = connection["account_identifier"].strip()
        r_link = await http_client.post(
            f"{base_url}/api/v2/accounts/verify-link",
            headers={"X-Partner-Key": partner_key},
            json={"provider_code": pcode, "account_number": acc_num},
            timeout=8.0,
        )
        if r_link.status_code >= 400:
            raise AppError("OPENBANK_VERIFY_FAILED", f"Không thể kết nối tài khoản {pcode} ({r_link.status_code})", status_code=502)
        acct_tok = r_link.json().get("account_access_token")
        r_tx = await http_client.get(
            f"{base_url}/api/v2/accounts/transactions",
            headers={"X-Account-Token": acct_tok},
            timeout=8.0,
        )
        if r_tx.status_code >= 400:
            raise AppError("OPENBANK_TX_FAILED", "Không thể tải sao kê giao dịch", status_code=502)
        data = r_tx.json()
        return [
            {
                "external_item_id": str(tx.get("tx_id")),
                "item_kind": "TRANSACTION",
                "title": str(tx.get("content") or "Giao dịch ngân hàng"),
                "period_label": str(tx.get("type") or "EXPENSE"),
                "amount": float(tx.get("amount") or 0),
                "item_status": str(tx.get("type") or "COMPLETED"),
                "occurred_or_due_at": tx.get("occurred_at"),
                "raw_payload": tx,
            }
            for tx in (data.get("transactions") or [])
        ]


class SepayDriver(BaseAppDriver):
    driver_key = "SEPAY_DRIVER"
    display_name = "SePay Bank Hub (OAuth2 & Webhook IPN)"


class WebhookBridgeDriver(BaseAppDriver):
    driver_key = "WEBHOOK_DRIVER"
    display_name = "Inbound Webhook / API Key Bridge"


class EWalletDriver(OpenBankingDriver):
    driver_key = "EWALLET_DRIVER"
    display_name = "E-Wallet Account Link"


DRIVER_REGISTRY: Dict[str, BaseAppDriver] = {
    cls.driver_key: cls()
    for cls in (
        BaseAppDriver,
        SepayDriver,
        OpenBankingDriver,
        WebhookBridgeDriver,
        EWalletDriver,
        UtilityBillerDriver,
        TdtuTuitionDriver,
    )
}


def get_driver(driver_key: str) -> BaseAppDriver:
    return DRIVER_REGISTRY.get((driver_key or "").upper(), DRIVER_REGISTRY["GENERIC_DRIVER"])


def list_registered_drivers() -> list[dict]:
    return [{"driver_key": k, "display_name": drv.display_name} for k, drv in DRIVER_REGISTRY.items()]
