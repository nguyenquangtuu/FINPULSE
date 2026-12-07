import asyncio
import logging
import time
from collections import defaultdict
from decimal import Decimal
from typing import List, Dict, Any, Optional
import httpx
from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("analytics-service.service")

_http_client: httpx.AsyncClient | None = None
_tx_inflight: Dict[tuple, asyncio.Task] = {}
_cat_inflight: asyncio.Task | None = None
_cat_cache: tuple[float, Dict[str, Dict[str, Any]]] | None = None
_CAT_CACHE_TTL_SEC = 5.0


def get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(10.0, connect=3.0),
            limits=httpx.Limits(max_connections=80, max_keepalive_connections=30, keepalive_expiry=60.0),
        )
    return _http_client


async def close_http_client():
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None


def _is_balance_adjustment(t: Dict[str, Any]) -> bool:
    return t.get("category_id") is None and str(t.get("note") or "").startswith("[Điều chỉnh số dư]")


class AnalyticsService:
    @staticmethod
    async def _do_fetch_user_transactions(user_id: str, from_date: Optional[str], to_date: Optional[str]) -> List[Dict[str, Any]]:
        client = get_http_client()
        all_items: List[Dict[str, Any]] = []
        page = 1
        page_size = 5000

        while True:
            params: Dict[str, Any] = {"user_id": user_id, "page": page, "limit": page_size}
            if from_date:
                params["from_date"] = from_date
            if to_date:
                params["to_date"] = to_date

            resp = await client.get(
                f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/user-transactions",
                params=params,
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=8.0,
            )
            if resp.status_code != 200:
                raise AppError("FINANCE_SERVICE_ERROR", "Không thể lấy dữ liệu giao dịch từ finance-core-service", status_code=502)
            batch = resp.json().get("data", [])
            all_items.extend(batch)
            if len(batch) < page_size or page >= 20:
                break
            page += 1

        return all_items

    @staticmethod
    async def fetch_user_transactions(user_id: str, from_date: Optional[str] = None, to_date: Optional[str] = None) -> List[Dict[str, Any]]:
        key = (user_id, from_date or "", to_date or "")
        inflight = _tx_inflight.get(key)
        if inflight is None:
            inflight = asyncio.create_task(
                AnalyticsService._do_fetch_user_transactions(user_id, from_date, to_date)
            )
            _tx_inflight[key] = inflight
            inflight.add_done_callback(lambda _: _tx_inflight.pop(key, None))
        return await inflight

    @staticmethod
    async def _do_fetch_category_map() -> Dict[str, Dict[str, Any]]:
        global _cat_cache
        client = get_http_client()
        try:
            resp = await client.get(
                f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/all/list",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=4.0,
            )
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                result = {item["category_id"]: item for item in items}
                _cat_cache = (time.monotonic(), result)
                return result
        except Exception as e:
            logger.warning(f"Could not load categories map: {e}")
        if _cat_cache is not None:
            return _cat_cache[1]
        return {}

    @staticmethod
    async def fetch_user_category_map(user_id: str) -> Dict[str, Dict[str, Any]]:
        client = get_http_client()
        try:
            resp = await client.get(
                f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/for-user/{user_id}",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=4.0,
            )
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                if items:
                    return {item["category_id"]: item for item in items}
        except Exception as e:
            logger.warning(f"Could not load personalized category map for {user_id}: {e}")
        return await AnalyticsService.fetch_category_map()

    @staticmethod
    async def fetch_category_map() -> Dict[str, Dict[str, Any]]:
        global _cat_inflight
        now = time.monotonic()
        if _cat_cache is not None and (now - _cat_cache[0]) < _CAT_CACHE_TTL_SEC:
            return _cat_cache[1]

        if _cat_inflight is None:
            _cat_inflight = asyncio.create_task(AnalyticsService._do_fetch_category_map())

            def _clear(_):
                global _cat_inflight
                _cat_inflight = None

            _cat_inflight.add_done_callback(_clear)
        return await _cat_inflight

    @staticmethod
    def _compute_all(
        transactions: List[Dict[str, Any]],
        cat_map: Dict[str, Dict[str, Any]],
        include_insights: bool = False,
    ) -> Dict[str, Any]:
        total_income = Decimal(0)
        total_expense = Decimal(0)
        cat_totals: Dict[Optional[str], Decimal] = defaultdict(lambda: Decimal(0))
        trends_map: Dict[str, Dict[str, Decimal]] = defaultdict(
            lambda: {"income": Decimal(0), "expense": Decimal(0)}
        )
        date_totals: Dict[str, Decimal] = defaultdict(lambda: Decimal(0))
        expense_count = 0

        for t in transactions:
            if _is_balance_adjustment(t):
                continue
            amt = Decimal(str(t["amount"]))
            t_type = t["type"]
            d_str = str(t["transaction_date"])[:10]
            if t_type == "INCOME":
                total_income += amt
                trends_map[d_str]["income"] += amt
            elif t_type == "EXPENSE":
                total_expense += amt
                trends_map[d_str]["expense"] += amt
                cat_totals[t["category_id"]] += amt
                expense_count += 1
                if include_insights:
                    date_totals[d_str] += amt

        net_cashflow = total_income - total_expense
        savings_rate = round(float(net_cashflow / total_income * Decimal(100)), 2) if total_income > 0 else 0.0
        summary = {
            "total_income": float(total_income),
            "total_expense": float(total_expense),
            "net_cashflow": float(net_cashflow),
            "savings_rate": savings_rate,
            "transaction_count": len(transactions),
        }

        breakdown = []
        for cat_id, amount in cat_totals.items():
            cat_info = cat_map.get(cat_id, {}) if cat_id else {}
            pct = round(float(amount / total_expense * Decimal(100)), 2) if total_expense > 0 else 0.0
            breakdown.append({
                "category_id": cat_id,
                "category_name": cat_info.get("name", "Chưa phân loại"),
                "color": cat_info.get("color", "#6B7280"),
                "icon": cat_info.get("icon", "folder"),
                "total_amount": float(amount),
                "percentage": pct,
            })
        breakdown.sort(key=lambda x: x["total_amount"], reverse=True)

        trends = [
            {
                "date": d,
                "income": float(trends_map[d]["income"]),
                "expense": float(trends_map[d]["expense"]),
                "net": float(trends_map[d]["income"] - trends_map[d]["expense"]),
            }
            for d in sorted(trends_map.keys())
        ]

        result: Dict[str, Any] = {
            "cashflow": summary,
            "breakdown": breakdown,
            "trends": trends,
        }

        if include_insights:
            top_category = None
            if cat_totals:
                top_cat_id = max(cat_totals, key=cat_totals.get)
                top_category = {
                    "category_id": top_cat_id,
                    "category_name": (cat_map.get(top_cat_id, {}) if top_cat_id else {}).get("name", "Chưa phân loại"),
                    "amount": float(cat_totals[top_cat_id]),
                }
            peak_day = None
            if date_totals:
                top_date = max(date_totals, key=date_totals.get)
                peak_day = {
                    "date": top_date,
                    "amount": float(date_totals[top_date]),
                }
            result["insights"] = {
                "top_category": top_category,
                "peak_day": peak_day,
                "total_expenses_count": expense_count,
            }

        return result

    @staticmethod
    async def get_overview(
        user_id: str,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        include_insights: bool = False,
    ) -> Dict[str, Any]:
        transactions, cat_map = await asyncio.gather(
            AnalyticsService.fetch_user_transactions(user_id, from_date, to_date),
            AnalyticsService.fetch_user_category_map(user_id),
        )
        return AnalyticsService._compute_all(transactions, cat_map, include_insights=include_insights)

    @staticmethod
    async def get_cashflow_summary(user_id: str, from_date: Optional[str] = None, to_date: Optional[str] = None) -> Dict[str, Any]:
        transactions = await AnalyticsService.fetch_user_transactions(user_id, from_date, to_date)
        return AnalyticsService._compute_all(transactions, {}, include_insights=False)["cashflow"]

    @staticmethod
    async def get_expense_breakdown(user_id: str, from_date: Optional[str] = None, to_date: Optional[str] = None) -> List[Dict[str, Any]]:
        transactions, cat_map = await asyncio.gather(
            AnalyticsService.fetch_user_transactions(user_id, from_date, to_date),
            AnalyticsService.fetch_user_category_map(user_id),
        )
        return AnalyticsService._compute_all(transactions, cat_map, include_insights=False)["breakdown"]

    @staticmethod
    async def get_trends(user_id: str, from_date: Optional[str] = None, to_date: Optional[str] = None) -> List[Dict[str, Any]]:
        transactions = await AnalyticsService.fetch_user_transactions(user_id, from_date, to_date)
        return AnalyticsService._compute_all(transactions, {}, include_insights=False)["trends"]

    @staticmethod
    async def get_insights(user_id: str, from_date: Optional[str] = None, to_date: Optional[str] = None) -> Dict[str, Any]:
        transactions, cat_map = await asyncio.gather(
            AnalyticsService.fetch_user_transactions(user_id, from_date, to_date),
            AnalyticsService.fetch_user_category_map(user_id),
        )
        return AnalyticsService._compute_all(transactions, cat_map, include_insights=True)["insights"]
