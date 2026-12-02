import unicodedata
from typing import Optional


# Default system category UUIDs seeded in category-service/db/init.sql
CAT_INCOME_SALARY = "10000000-0000-0000-0000-000000000001"
CAT_INCOME_BONUS = "10000000-0000-0000-0000-000000000002"
CAT_INCOME_INVEST = "10000000-0000-0000-0000-000000000003"
CAT_INCOME_OTHER = "10000000-0000-0000-0000-000000000005"

CAT_EXP_FOOD = "20000000-0000-0000-0000-000000000001"
CAT_EXP_COFFEE = "20000000-0000-0000-0001-000000000001"
CAT_EXP_GROCERY = "20000000-0000-0000-0001-000000000002"
CAT_EXP_TRANSPORT = "20000000-0000-0000-0000-000000000002"
CAT_EXP_SHOPPING = "20000000-0000-0000-0000-000000000003"
CAT_EXP_BILLS = "20000000-0000-0000-0000-000000000004"
CAT_EXP_UTILITY = "20000000-0000-0000-0004-000000000001"
CAT_EXP_INTERNET = "20000000-0000-0000-0004-000000000002"
CAT_EXP_ENTERTAIN = "20000000-0000-0000-0000-000000000005"
CAT_EXP_EDU = "20000000-0000-0000-0000-000000000006"
CAT_EXP_HEALTH = "20000000-0000-0000-0000-000000000007"
CAT_EXP_OTHER = "20000000-0000-0000-0000-000000000008"

INCOME_RULES = [
    (["luong", "salary", "payroll", "tra luong"], CAT_INCOME_SALARY),
    (["thuong", "bonus", "li xi"], CAT_INCOME_BONUS),
    (["lai suat", "co tuc", "chung khoan", "lai tiet kiem", "interest"], CAT_INCOME_INVEST),
]

EXPENSE_RULES = [
    (["highlands", "starbucks", "phuc long", "katina", "tra sua", "cafe", "coffee", "ca phe"], CAT_EXP_COFFEE),
    (["bach hoa xanh", "winmart", "coopmart", "lotte", "aeon", "sieu thi", "di cho", "circle k"], CAT_EXP_GROCERY),
    (["grabfood", "shopeefood", "baemin", "an uong", "com", "pho", "bun", "nha hang", "kfc", "pizza"], CAT_EXP_FOOD),
    (["grab", "be ", "xanh sm", "gojek", "xang", "petrolimex", "pvoil", "ve may bay", "gui xe", "etc"], CAT_EXP_TRANSPORT),
    (["tien dien", "evn", "tien nuoc", "sawaco", "hoa don dien", "hoa don nuoc"], CAT_EXP_UTILITY),
    (["fpt", "viettel", "vnpt", "internet", "wifi", "4g", "5g", "tien nha", "thue phong"], CAT_EXP_INTERNET),
    (["dien may", "the gioi di dong", "shopee", "lazada", "tiki", "tiktok shop", "uniqlo", "mua sam"], CAT_EXP_SHOPPING),
    (["cgv", "galaxy", "netflix", "spotify", "du lich", "khach san", "agoda", "traveloka"], CAT_EXP_ENTERTAIN),
    (["hoc phi", "tdtu", "dai hoc", "sach", "fahasa", "khoa hoc"], CAT_EXP_EDU),
    (["nha thuoc", "pharmacity", "long chau", "benh vien", "phong kham", "kham benh"], CAT_EXP_HEALTH),
]


def _normalize_text(text: Optional[str]) -> str:
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFD", text.lower())
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d")


def suggest_category_id(trans_type: str, content: Optional[str]) -> str:
    """Suggest a FinPulse default category ID from transaction description keywords."""
    norm = _normalize_text(content)
    rules = INCOME_RULES if trans_type == "INCOME" else EXPENSE_RULES
    for keywords, cat_id in rules:
        if any(kw in norm for kw in keywords):
            return cat_id
    return CAT_INCOME_OTHER if trans_type == "INCOME" else CAT_EXP_OTHER
