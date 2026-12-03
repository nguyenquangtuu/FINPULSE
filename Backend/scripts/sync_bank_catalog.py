"""Sinh danh muc Ngan hang / Vi dien tu cho bo chon "Vi tai chinh".

VietQR cong bo danh sach ngan hang thanh vien NAPAS kem ma BIN va logo:

    GET https://api.vietqr.io/v2/banks

Neu goi API nay tu trinh duyet moi lan mo form thi se cham, phu thuoc mang va
se vo ngay khi may demo khong co internet. Vi vay script nay chi chay MOT LAN de
snapshot du lieu ve repository:

    Backend/finance-core-service/app/finance/data/account_catalog.json  -> finance-core-service phuc vu qua REST API
    Frontend/src/constants/accountCatalog.json                          -> ban du phong (offline) cho UI

Chay lai khi danh sach ngan hang thay doi:

    python Backend/scripts/sync_bank_catalog.py
"""

import json
import unicodedata
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

VIETQR_BANKS_URL = "https://api.vietqr.io/v2/banks"

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_OUT = (
    REPO_ROOT / "Backend" / "finance-core-service" / "app" / "finance" / "data" / "account_catalog.json"
)
FRONTEND_OUT = REPO_ROOT / "Frontend" / "src" / "constants" / "accountCatalog.json"

# Thu tu uu tien hien thi o nhom "Pho bien" cua bo chon ngan hang.
POPULAR_BANK_CODES = [
    "VCB",
    "ICB",
    "BIDV",
    "VBA",
    "MB",
    "TCB",
    "ACB",
    "VPB",
    "TPB",
    "STB",
    "HDB",
    "VIB",
    "LPB",
    "MSB",
    "SHB",
    "EIB",
]

# Cac ma trong payload VietQR thuc chat la vi dien tu -> tach sang nhom rieng.
E_WALLET_CODES = {
    "momo": {"shortName": "MoMo", "name": "Ví điện tử MoMo", "color": "#A50064"},
    "zalopay": {"shortName": "ZaloPay", "name": "Ví điện tử ZaloPay", "color": "#0068FF"},
    "vtlmoney": {"shortName": "Viettel Money", "name": "Ví điện tử Viettel Money", "color": "#EE0033"},
    "vnptmoney": {"shortName": "VNPT Money", "name": "Ví điện tử VNPT Money", "color": "#1D6BB5"},
}

# Vi pho bien nhung chua nam trong danh sach VietQR: khong co logo -> UI tu ve monogram.
EXTRA_E_WALLETS = [
    {"code": "SHOPEEPAY", "bin": None, "shortName": "ShopeePay", "name": "Ví điện tử ShopeePay", "color": "#EE4D2D", "logo": None},
    {"code": "VNPAY", "bin": None, "shortName": "VNPAY", "name": "Ví điện tử VNPAY", "color": "#005BAA", "logo": None},
    {"code": "MOCA", "bin": None, "shortName": "Moca", "name": "Ví Moca (Grab)", "color": "#00B14F", "logo": None},
    {"code": "FOXPAY", "bin": None, "shortName": "Foxpay", "name": "Ví điện tử Foxpay", "color": "#F26522", "logo": None},
    {"code": "TRUEMONEY", "bin": None, "shortName": "TrueMoney", "name": "Ví điện tử TrueMoney", "color": "#FF6600", "logo": None},
]

POPULAR_E_WALLET_CODES = ["MOMO", "ZALOPAY", "SHOPEEPAY", "VTLMONEY", "VNPAY", "MOCA"]


def fetch_vietqr_banks() -> list:
    """Tai danh sach ngan hang tu VietQR (khong can thu vien ngoai)."""
    request = urllib.request.Request(
        VIETQR_BANKS_URL,
        headers={"Accept": "application/json", "User-Agent": "finpulse-catalog-sync/1.0"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if payload.get("code") != "00":
        raise RuntimeError(f"VietQR tra ve ma loi: {payload.get('code')} - {payload.get('desc')}")

    return payload.get("data") or []


def nfc(value: str) -> str:
    """Chuan hoa Unicode ve NFC de tim kiem / so khop on dinh."""
    return unicodedata.normalize("NFC", value or "").strip()


def build_catalog(raw_banks: list) -> dict:
    banks, e_wallets = [], []

    for item in raw_banks:
        code = str(item.get("code") or "").strip()
        if not code:
            continue

        normalized = code.upper()
        if code.lower() in E_WALLET_CODES:
            meta = E_WALLET_CODES[code.lower()]
            e_wallets.append(
                {
                    "code": normalized,
                    "bin": item.get("bin"),
                    "shortName": meta["shortName"],
                    "name": meta["name"],
                    "color": meta["color"],
                    "logo": item.get("logo"),
                    "popular": normalized in POPULAR_E_WALLET_CODES,
                }
            )
            continue

        banks.append(
            {
                "code": normalized,
                "bin": item.get("bin"),
                "shortName": nfc(item.get("shortName") or item.get("short_name") or normalized),
                "name": nfc(item.get("name")),
                "logo": item.get("logo"),
                "popular": normalized in POPULAR_BANK_CODES,
            }
        )

    known_e_wallets = {wallet["code"] for wallet in e_wallets}
    for extra in EXTRA_E_WALLETS:
        if extra["code"] in known_e_wallets:
            continue
        e_wallets.append({**extra, "popular": extra["code"] in POPULAR_E_WALLET_CODES})

    def sort_key(item, popular_codes):
        code = item["code"]
        rank = popular_codes.index(code) if code in popular_codes else len(popular_codes)
        return (not item["popular"], rank, item["shortName"].lower())

    banks.sort(key=lambda bank: sort_key(bank, POPULAR_BANK_CODES))
    e_wallets.sort(key=lambda wallet: sort_key(wallet, POPULAR_E_WALLET_CODES))

    return {
        "version": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": VIETQR_BANKS_URL,
        "banks": banks,
        "eWallets": e_wallets,
    }


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def main() -> None:
    catalog = build_catalog(fetch_vietqr_banks())
    write_json(BACKEND_OUT, catalog)
    write_json(FRONTEND_OUT, catalog)
    print(
        f"Da dong bo {len(catalog['banks'])} ngan hang va {len(catalog['eWallets'])} vi dien tu "
        f"(version {catalog['version']})."
    )
    print(f" -> {BACKEND_OUT}")
    print(f" -> {FRONTEND_OUT}")


if __name__ == "__main__":
    main()