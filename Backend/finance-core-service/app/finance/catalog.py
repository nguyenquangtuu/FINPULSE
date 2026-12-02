"""Danh mục tham chiếu Ngân hàng / Ví điện tử cho bộ chọn "Ví tài chính".

Dữ liệu được snapshot từ VietQR (xem ``Backend/scripts/sync_bank_catalog.py``) và
phục vụ qua REST API để mọi client dùng chung một nguồn duy nhất. Đây là dữ liệu
tham chiếu tĩnh (reference data), không phải dữ liệu người dùng, nên không cần
lưu vào database-per-service.
"""

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger("finance-core-service.catalog")

CATALOG_FILE = Path(__file__).resolve().parent / "data" / "account_catalog.json"


@lru_cache(maxsize=1)
def get_catalog() -> Dict[str, Any]:
    """Đọc snapshot catalog một lần duy nhất (cache trong bộ nhớ tiến trình)."""
    try:
        with CATALOG_FILE.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        logger.error("Không đọc được account catalog tại %s: %s", CATALOG_FILE, exc)
        return {"version": None, "source": None, "banks": [], "eWallets": []}

    return {
        "version": data.get("version"),
        "source": data.get("source"),
        "banks": data.get("banks") or [],
        "eWallets": data.get("eWallets") or [],
    }


def list_banks() -> List[Dict[str, Any]]:
    return get_catalog()["banks"]


def list_e_wallets() -> List[Dict[str, Any]]:
    return get_catalog()["eWallets"]