import asyncio
import logging
import time
import httpx
from typing import List, Dict, Any, Optional
from collections import defaultdict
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


class AnalyticsService:
    @staticmethod
    async def _do_fetch_user_transactions(user_id: str, from_date: Optional[str], to_date: Optional[str]) -> List[Dict[str, Any]]:
        params = {"user_id": user_id}
        if from_date:
            params["from_date"] = from_date
        if to_date:
            params["to_date"] = to_date

        client = get_http_client()
        resp = await client.get(
            f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/user-transactions",
            params=params,
            headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
            timeout=5.0,
        )
        if resp.status_code != 200:
            raise AppError("FINANCE_SERVICE_ERROR", "Không thể lấy dữ liệu giao dịch từ finance-core-service", status_code=502)
        return resp.json().get("data", [])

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
        total_income = 0.0
        total_expense = 0.0
        cat_totals = defaultdict(float)
        trends_map = defaultdict(lambda: {"income": 0.0, "expense": 0.0})
        date_totals = defaultdict(float)
        expense_count = 0

        for t in transactions:
            amt = float(t["amount"])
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
        savings_rate = round((net_cashflow / total_income * 100), 2) if total_income > 0 else 0.0
        summary = {
            "total_income": total_income,
            "total_expense": total_expense,
            "net_cashflow": net_cashflow,
            "savings_rate": savings_rate,
            "transaction_count": len(transactions),
        }

        breakdown = []
        for cat_id, amount in cat_totals.items():
            cat_info = cat_map.get(cat_id, {})
            pct = round((amount / total_expense * 100), 2) if total_expense > 0 else 0.0
            breakdown.append({
                "category_id": cat_id,
                "category_name": cat_info.get("name", "Chưa phân loại"),
                "color": cat_info.get("color", "#6B7280"),
                "icon": cat_info.get("icon", "folder"),
                "total_amount": amount,
                "percentage": pct,
            })
        breakdown.sort(key=lambda x: x["total_amount"], reverse=True)

        trends = [
            {
                "date": d,
                "income": trends_map[d]["income"],
                "expense": trends_map[d]["expense"],
                "net": trends_map[d]["income"] - trends_map[d]["expense"],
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
                    "category_name": cat_map.get(top_cat_id, {}).get("name", "Chưa phân loại"),
                    "amount": cat_totals[top_cat_id],
                }
            peak_day = None
            if date_totals:
                top_date = max(date_totals, key=date_totals.get)
                peak_day = {
                    "date": top_date,
                    "amount": date_totals[top_date],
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
        total_income = 0.0
        total_expense = 0.0

        for t in transactions:
            amt = float(t["amount"])
            if t["type"] == "INCOME":
                total_income += amt
            elif t["type"] == "EXPENSE":
                total_expense += amt

        net_cashflow = total_income - total_expense
        savings_rate = round((net_cashflow / total_income * 100), 2) if total_income > 0 else 0.0

        return {
            "total_income": total_income,
            "total_expense": total_expense,
            "net_cashflow": net_cashflow,
            "savings_rate": savings_rate,
            "transaction_count": len(transactions),
        }

    @staticmethod
    async def get_expense_breakdown(user_id: str, from_date: Optional[str] = None, to_date: Optional[str] = None) -> List[Dict[str, Any]]:
        transactions = await AnalyticsService.fetch_user_transactions(user_id, from_date, to_date)
        cat_map = await AnalyticsService.fetch_user_category_map(user_id)

        cat_totals = defaultdict(float)
        total_expense = 0.0

        for t in transactions:
            if t["type"] == "EXPENSE":
                amt = float(t["amount"])
                cat_totals[t["category_id"]] += amt
                total_expense += amt

        breakdown = []
        for cat_id, amount in cat_totals.items():
            cat_info = cat_map.get(cat_id, {})
            pct = round((amount / total_expense * 100), 2) if total_expense > 0 else 0.0
            breakdown.append({
                "category_id": cat_id,
                "category_name": cat_info.get("name", "Chưa phân loại"),
                "color": cat_info.get("color", "#6B7280"),
                "icon": cat_info.get("icon", "folder"),
                "total_amount": amount,
                "percentage": pct,
            })

        breakdown.sort(key=lambda x: x["total_amount"], reverse=True)
        return breakdown

    @staticmethod
    async def get_trends(user_id: str, from_date: Optional[str] = None, to_date: Optional[str] = None) -> List[Dict[str, Any]]:
        transactions = await AnalyticsService.fetch_user_transactions(user_id, from_date, to_date)
        trends_map = defaultdict(lambda: {"income": 0.0, "expense": 0.0})

        for t in transactions:
            # Group by date YYYY-MM-DD
            d_str = str(t["transaction_date"])[:10]
            amt = float(t["amount"])
            if t["type"] == "INCOME":
                trends_map[d_str]["income"] += amt
            elif t["type"] == "EXPENSE":
                trends_map[d_str]["expense"] += amt

        sorted_dates = sorted(trends_map.keys())
        return [
            {
                "date": d,
                "income": trends_map[d]["income"],
                "expense": trends_map[d]["expense"],
                "net": trends_map[d]["income"] - trends_map[d]["expense"],
            }
            for d in sorted_dates
        ]

    @staticmethod
    async def get_insights(user_id: str, from_date: Optional[str] = None, to_date: Optional[str] = None) -> Dict[str, Any]:
        transactions = await AnalyticsService.fetch_user_transactions(user_id, from_date, to_date)
        cat_map = await AnalyticsService.fetch_user_category_map(user_id)

        cat_totals = defaultdict(float)
        date_totals = defaultdict(float)

        for t in transactions:
            if t["type"] == "EXPENSE":
                amt = float(t["amount"])
                cat_totals[t["category_id"]] += amt
                d_str = str(t["transaction_date"])[:10]
                date_totals[d_str] += amt

        top_category = None
        if cat_totals:
            top_cat_id = max(cat_totals, key=cat_totals.get)
            top_category = {
                "category_id": top_cat_id,
                "category_name": cat_map.get(top_cat_id, {}).get("name", "Chưa phân loại"),
                "amount": cat_totals[top_cat_id],
            }

        peak_day = None
        if date_totals:
            top_date = max(date_totals, key=date_totals.get)
            peak_day = {
                "date": top_date,
                "amount": date_totals[top_date],
            }

        return {
            "top_category": top_category,
            "peak_day": peak_day,
            "total_expenses_count": sum(1 for t in transactions if t["type"] == "EXPENSE"),
        }
