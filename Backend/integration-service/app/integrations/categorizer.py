from __future__ import annotations

import unicodedata
from typing import Any, Dict, List, Optional


def _strip_accents(value: str) -> str:
    nfkd = unicodedata.normalize("NFD", str(value or ""))
    no_marks = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return no_marks.replace("đ", "d").replace("Đ", "D").lower().strip()


# Keyword heuristics -> preferred Vietnamese category name substrings
EXPENSE_RULES: List[tuple[tuple[str, ...], tuple[str, ...]]] = [
    (("tien dien", "evn", "sawaco", "tien nuoc", "cap nuoc", "internet", "fpt", "vnpt", "viettel"), ("hoa don", "dien nuoc", "sinh hoat")),
    (("hoc phi", "tdtu", "tuition", "dai hoc", "truong"), ("giao duc", "hoc tap", "sinh hoat")),
    (("highlands", "coffee", "ca phe", "grabfood", "bun bo", "com", "nha hang", "an uong"), ("an ngoai", "an uong")),
    (("coopmart", "sieu thi", "di cho", "bach hoa"), ("di cho", "mua sam", "an uong")),
    (("cgv", "cinema", "xem phim", "shopee", "lazada", "mua sam"), ("mua sam", "do dung")),
    (("grab", "be ", "xanh sm", "do xang", "petrolimex"), ("dat xe", "do xang", "di chuyen")),
]

INCOME_RULES: List[tuple[tuple[str, ...], tuple[str, ...]]] = [
    (("luong", "salary", "payroll"), ("tien luong", "luong")),
    (("thuong", "bonus", "hoan tien", "refund"), ("tien thuong", "tien lai")),
]


def match_best_category_id(
    categories: List[Dict[str, Any]],
    tx_type: str,
    text_hint: str,
    app_id: str = "",
) -> Optional[str]:
    """Selects the most appropriate active user/system category_id for a synced transaction or paid bill."""
    target_type = "INCOME" if str(tx_type).upper() == "INCOME" else "EXPENSE"
    pool = [
        c
        for c in (categories or [])
        if str(c.get("type", "")).upper() == target_type and not bool(c.get("is_archived"))
    ]
    if not pool:
        return None

    indexed = [(c["category_id"], _strip_accents(c.get("name", ""))) for c in pool]
    needle = _strip_accents(f"{app_id} {text_hint}")

    rules = INCOME_RULES if target_type == "INCOME" else EXPENSE_RULES
    for keywords, preferred_cat_names in rules:
        if any(kw in needle for kw in keywords):
            for pref in preferred_cat_names:
                for cid, cname in indexed:
                    if pref in cname:
                        return cid

    # Fallback: first non-archived root category of matching type
    return indexed[0][0]
