from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, Header, Query
from app.finance.schemas import (
    TransactionCreate,
    TransactionUpdate,
    BudgetCreate,
    BudgetUpdate,
    RecurringRuleCreate,
    RecurringRuleUpdate,
    WalletCreate,
    WalletUpdate,
    WalletAdjustBalance,
    TransferCreate,
    InternalWalletIntegrationLinkRequest,
    InternalExternalTransactionIngestRequest,
    InternalTransactionMatchRequest,
    InternalWalletBalanceReconcileRequest,
)
from app.finance.service import FinanceService
from app.finance.repository import FinanceRepository
from app.core.security import get_current_user_claims, verify_internal_key
from app.core.errors import success, AppError

from app.finance.catalog import get_catalog, list_banks, list_e_wallets
from app.core.cache import cache_get_json, cache_set_json

router = APIRouter()


@router.get("/catalog/providers")
async def get_provider_catalog(claims: dict = Depends(get_current_user_claims)):
    cached = await cache_get_json("catalog:providers:all")
    if cached is not None:
        return success(data=cached)
    data = get_catalog()
    await cache_set_json("catalog:providers:all", data, ttl_seconds=86400)
    return success(data=data)


@router.get("/catalog/banks")
async def get_bank_catalog(claims: dict = Depends(get_current_user_claims)):
    cached = await cache_get_json("catalog:providers:banks")
    if cached is not None:
        return success(data=cached)
    data = list_banks()
    await cache_set_json("catalog:providers:banks", data, ttl_seconds=86400)
    return success(data=data)


@router.get("/catalog/e-wallets")
async def get_e_wallet_catalog(claims: dict = Depends(get_current_user_claims)):
    cached = await cache_get_json("catalog:providers:e_wallets")
    if cached is not None:
        return success(data=cached)
    data = list_e_wallets()
    await cache_set_json("catalog:providers:e_wallets", data, ttl_seconds=86400)
    return success(data=data)

def _normalize_idempotency_key(raw_key: Optional[str]) -> Optional[str]:
    if raw_key is None:
        return None
    cleaned = raw_key.strip()
    if not cleaned:
        return None
    if len(cleaned) > 64:
        raise AppError("INVALID_IDEMPOTENCY_KEY", "Idempotency-Key không được vượt quá 64 ký tự", status_code=400)
    return cleaned


# --- TRANSACTIONS ---
@router.post("/transactions")
async def create_transaction(
    payload: TransactionCreate,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    claims: dict = Depends(get_current_user_claims),
):
    created = await FinanceService.create_transaction(
        user_id=claims["sub"],
        payload=payload.model_dump(),
        idempotency_key=_normalize_idempotency_key(idempotency_key),
    )
    return success(data=created, message="Ghi nhận giao dịch thành công")

@router.get("/transactions")
async def list_transactions(
    category_id: Optional[str] = Query(None),
    wallet_id: Optional[str] = Query(None),
    type: Optional[str] = Query(None, pattern="^(INCOME|EXPENSE|TRANSFER)$"),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
    keyword: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    claims: dict = Depends(get_current_user_claims),
):
    items, total = await FinanceRepository.list_transactions(
        user_id=claims["sub"],
        category_id=category_id,
        wallet_id=wallet_id,
        trans_type=type,
        from_date=from_date,
        to_date=to_date,
        keyword=keyword,
        page=page,
        limit=limit,
    )
    return success(data={"items": items, "total": total, "page": page, "limit": limit})

@router.get("/transactions/{transaction_id}")
async def get_transaction(
    transaction_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    trans = await FinanceRepository.get_transaction(transaction_id, claims["sub"])
    if not trans:
        raise AppError("TRANSACTION_NOT_FOUND", "Không tìm thấy giao dịch", status_code=404)
    return success(data=trans)

@router.put("/transactions/{transaction_id}")
async def update_transaction(
    transaction_id: str,
    payload: TransactionUpdate,
    claims: dict = Depends(get_current_user_claims),
):
    updated = await FinanceService.update_transaction(
        transaction_id=transaction_id,
        user_id=claims["sub"],
        payload=payload.model_dump(exclude_unset=True),
    )
    return success(data=updated, message="Cập nhật giao dịch thành công")

@router.delete("/transactions/{transaction_id}")
async def delete_transaction(
    transaction_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    await FinanceService.delete_transaction(transaction_id, claims["sub"])
    return success(message="Xóa giao dịch thành công")

# --- TRANSFERS ---
@router.post("/transfers")
async def create_transfer(
    payload: TransferCreate,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    claims: dict = Depends(get_current_user_claims),
):
    result = await FinanceService.create_transfer(
        claims["sub"],
        payload.model_dump(),
        idempotency_key=_normalize_idempotency_key(idempotency_key),
    )
    return success(data=result, message="Chuyển tiền giữa các ví thành công")

# --- WALLETS ---
@router.get("/wallets")
async def list_wallets(
    include_archived: bool = Query(False),
    claims: dict = Depends(get_current_user_claims),
):
    result = await FinanceService.list_wallets_with_summary(claims["sub"], include_archived=include_archived)
    return success(data=result)

@router.post("/wallets")
async def create_wallet(
    payload: WalletCreate,
    claims: dict = Depends(get_current_user_claims),
):
    created = await FinanceRepository.create_wallet(claims["sub"], payload.model_dump())
    return success(data=created, message="Tạo ví tài khoản thành công")

@router.get("/wallets/{wallet_id}")
async def get_wallet(
    wallet_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    wallet = await FinanceRepository.get_wallet(wallet_id, claims["sub"])
    if not wallet:
        raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví", status_code=404)
    return success(data=wallet)

@router.put("/wallets/{wallet_id}")
async def update_wallet(
    wallet_id: str,
    payload: WalletUpdate,
    claims: dict = Depends(get_current_user_claims),
):
    updated = await FinanceRepository.update_wallet(wallet_id, claims["sub"], payload.model_dump(exclude_unset=True))
    if not updated:
        raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví", status_code=404)
    return success(data=updated, message="Cập nhật thông tin ví thành công")

@router.delete("/wallets/{wallet_id}")
async def archive_wallet(
    wallet_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    archived = await FinanceService.archive_wallet_with_cascade(wallet_id, claims["sub"], cascade_to_integration=True)
    if not archived:
        raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví", status_code=404)
    return success(message="Lưu trữ ví thành công")

@router.post("/wallets/{wallet_id}/restore")
async def restore_wallet(
    wallet_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    restored = await FinanceRepository.restore_wallet(wallet_id, claims["sub"])
    if not restored:
        raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví cần khôi phục", status_code=404)
    return success(data=restored, message="Khôi phục ví thành công")

@router.post("/wallets/{wallet_id}/adjust-balance")
async def adjust_wallet_balance(
    wallet_id: str,
    payload: WalletAdjustBalance,
    claims: dict = Depends(get_current_user_claims),
):
    wallet, adj_tx = await FinanceRepository.adjust_wallet_balance_atomic(
        wallet_id=wallet_id,
        user_id=claims["sub"],
        actual_balance=payload.actual_balance,
        note=payload.note or "",
    )
    if not wallet:
        raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví đang hoạt động", status_code=404)
    return success(
        data={"wallet": wallet, "adjustment_transaction": adj_tx},
        message="Đã đối soát và điều chỉnh số dư ví",
    )

# --- BUDGETS ---
@router.post("/budgets")
async def create_budget(
    payload: BudgetCreate,
    claims: dict = Depends(get_current_user_claims),
):
    budget = await FinanceService.create_budget(claims["sub"], payload.model_dump())
    return success(data=budget, message="Thiết lập ngân sách thành công")

@router.get("/budgets")
async def list_budgets(claims: dict = Depends(get_current_user_claims)):
    budgets = await FinanceRepository.list_budgets(claims["sub"])
    return success(data=budgets)

@router.get("/budgets/history")
async def list_budget_history(
    claims: dict = Depends(get_current_user_claims),
    year: Optional[int] = Query(None, ge=1, le=9999),
    month: Optional[int] = Query(None, ge=1, le=12),
):
    if (year is None) != (month is None):
        raise AppError(
            "INVALID_HISTORY_MONTH",
            "Cần truyền đồng thời cả năm và tháng để lọc lịch sử ngân sách",
            status_code=400,
        )
    budgets = await FinanceRepository.list_budget_history(
        claims["sub"], year=year, month=month
    )
    return success(data=budgets)

@router.put("/budgets/{budget_id}")
async def update_budget(
    budget_id: str,
    payload: BudgetUpdate,
    claims: dict = Depends(get_current_user_claims),
):
    updated = await FinanceService.update_budget(
        budget_id=budget_id,
        user_id=claims["sub"],
        payload=payload.model_dump(exclude_unset=True),
    )
    return success(data=updated, message="Cập nhật hạn mức ngân sách thành công")

@router.delete("/budgets/{budget_id}")
async def delete_budget(
    budget_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    await FinanceRepository.delete_budget(budget_id, claims["sub"])
    return success(message="Xóa hạn mức ngân sách thành công")

# --- RECURRING TRANSACTIONS ---
@router.post("/recurring")
async def create_recurring_rule(
    payload: RecurringRuleCreate,
    claims: dict = Depends(get_current_user_claims),
):
    created = await FinanceRepository.create_recurring_rule(claims["sub"], payload.model_dump())
    return success(data=created, message="Thiết lập giao dịch định kỳ thành công")

@router.get("/recurring")
async def list_recurring_rules(claims: dict = Depends(get_current_user_claims)):
    rules = await FinanceRepository.list_recurring_rules(claims["sub"])
    return success(data=rules)

@router.put("/recurring/{recurring_id}")
async def update_recurring_rule(
    recurring_id: str,
    payload: RecurringRuleUpdate,
    claims: dict = Depends(get_current_user_claims),
):
    updated = await FinanceRepository.update_recurring_rule(
        recurring_id, claims["sub"], payload.model_dump(exclude_unset=True)
    )
    if not updated:
        raise AppError("RULE_NOT_FOUND", "Không tìm thấy giao dịch định kỳ", status_code=404)
    return success(data=updated, message="Cập nhật giao dịch định kỳ thành công")

@router.delete("/recurring/{recurring_id}")
async def delete_recurring_rule(
    recurring_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    deleted = await FinanceRepository.delete_recurring_rule(recurring_id, claims["sub"])
    if not deleted:
        raise AppError("RULE_NOT_FOUND", "Không tìm thấy giao dịch định kỳ", status_code=404)
    return success(message="Hủy giao dịch định kỳ thành công")

@router.post("/recurring/execute-due")
async def execute_due_recurring_for_user(claims: dict = Depends(get_current_user_claims)):
    res = await FinanceService.execute_due_recurring(user_id=claims["sub"])
    return success(data=res, message="Thực thi quét giao dịch định kỳ thành công")

# --- INTERNAL INTER-SERVICE CALLS ---
@router.get("/internal/stats", dependencies=[Depends(verify_internal_key)])
async def get_finance_adoption_stats_internal():
    stats = await FinanceRepository.get_platform_adoption_stats()
    return success(data=stats)

@router.post("/internal/users/{user_id}/init-default-wallet", dependencies=[Depends(verify_internal_key)])
async def init_default_wallet_internal(user_id: str):
    wallet = await FinanceRepository.init_default_wallet_if_empty(user_id)
    return success(data=wallet, message="Khởi tạo ví tiền mặt mặc định thành công")

@router.get("/internal/categories/usage-map", dependencies=[Depends(verify_internal_key)])
async def get_categories_usage_map_internal():
    usage_map = await FinanceRepository.get_category_usage_map()
    return success(data=usage_map)

@router.get("/internal/users/logged-today", dependencies=[Depends(verify_internal_key)])
async def list_users_logged_today_internal():
    user_ids = await FinanceRepository.list_users_with_transactions_today()
    return success(data=user_ids)

@router.delete("/internal/users/{user_id}", dependencies=[Depends(verify_internal_key)])
async def purge_user_finance_internal(user_id: str):
    purged = await FinanceRepository.purge_user_data(user_id)
    return success(data=purged, message="Đã thu dọn toàn bộ dữ liệu tài chính của người dùng")

@router.post("/internal/recurring/execute-due", dependencies=[Depends(verify_internal_key)])
async def execute_due_recurring_internal():
    res = await FinanceService.execute_due_recurring()
    return success(data=res, message="Thực thi quét giao dịch định kỳ thành công")

@router.get("/internal/user-transactions", dependencies=[Depends(verify_internal_key)])
async def get_user_transactions_internal(
    user_id: str = Query(...),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(5000, ge=1, le=20000),
):
    items, total = await FinanceRepository.list_transactions(
        user_id=user_id,
        from_date=from_date,
        to_date=to_date,
        page=page,
        limit=limit,
    )
    return success(data=items, message=f"total={total}")


@router.get("/internal/user-analytics-aggregate", dependencies=[Depends(verify_internal_key)])
async def get_user_analytics_aggregate_internal(
    user_id: str = Query(...),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
):
    agg = await FinanceRepository.aggregate_user_analytics(
        user_id=user_id,
        from_date=from_date,
        to_date=to_date,
    )
    return success(data=agg)


@router.post("/internal/wallets/link-integration", dependencies=[Depends(verify_internal_key)])
async def link_integration_wallet_internal(payload: InternalWalletIntegrationLinkRequest):
    wallet = await FinanceRepository.link_integration_wallet_atomic(payload.model_dump())
    return success(data=wallet, message="Đã liên kết ví với ứng dụng tích hợp")


@router.delete("/internal/wallets/{wallet_id}/cascade-unlink", dependencies=[Depends(verify_internal_key)])
async def cascade_unlink_wallet_internal(
    wallet_id: str,
    user_id: str = Query(...),
):
    archived = await FinanceService.archive_wallet_with_cascade(
        wallet_id=wallet_id,
        user_id=user_id,
        cascade_to_integration=False,
    )
    return success(data={"archived": archived}, message="Đã xóa/lưu trữ ví theo liên kết ứng dụng")


@router.post("/internal/transactions/ingest-external", dependencies=[Depends(verify_internal_key)])
async def ingest_external_synced_transaction_internal(payload: InternalExternalTransactionIngestRequest):
    idem_key = _normalize_idempotency_key(payload.idempotency_key)
    # Khoản ngoài (sao kê/hóa đơn) đã từng được ghi sổ -> trả lại giao dịch cũ, KHÔNG tạo bản trùng.
    # Xảy ra khi người dùng ngắt rồi kết nối lại cùng tài khoản (ví mới khác ví cũ nên không thể
    # đi qua bước so khớp payload idempotency thông thường).
    if idem_key:
        existing = await FinanceRepository.get_transaction_by_idempotency_key(payload.user_id, idem_key)
        if existing:
            existing = dict(existing)
            existing["deduplicated"] = True
            return success(data=existing, message="Khoản này đã có trong Sổ thu chi")
    tx_date = payload.transaction_date.replace(tzinfo=None) if (payload.transaction_date and payload.transaction_date.tzinfo) else payload.transaction_date
    created = await FinanceService.create_transaction(
        user_id=payload.user_id,
        payload={
            "wallet_id": payload.wallet_id,
            "category_id": payload.category_id,
            "amount": payload.amount,
            "type": payload.type,
            "transaction_date": tx_date,
            "note": payload.note,
        },
        idempotency_key=idem_key,
        adjust_wallet_balance=payload.adjust_wallet_balance,
    )
    return success(data=created, message="Đã đồng bộ giao dịch vào Sổ thu chi")


@router.post("/internal/transactions/find-match", dependencies=[Depends(verify_internal_key)])
async def find_matching_transaction_internal(payload: InternalTransactionMatchRequest):
    ref_dt = (
        payload.reference_date.replace(tzinfo=None)
        if (payload.reference_date and payload.reference_date.tzinfo)
        else payload.reference_date
    )
    matched = await FinanceRepository.find_matching_expense_transaction(
        user_id=payload.user_id,
        amount=payload.amount,
        reference_date=ref_dt,
        window_days=payload.window_days,
        hints=payload.hints,
    )
    return success(data={"matched": matched})


@router.post("/internal/wallets/{wallet_id}/reconcile-balance", dependencies=[Depends(verify_internal_key)])
async def reconcile_wallet_balance_internal(
    wallet_id: str,
    payload: InternalWalletBalanceReconcileRequest,
):
    wallet, adj_tx = await FinanceRepository.adjust_wallet_balance_atomic(
        wallet_id=wallet_id,
        user_id=payload.user_id,
        actual_balance=payload.actual_balance,
        note=payload.note or "Đối chiếu số dư ngân hàng",
    )
    if not wallet:
        raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví đang hoạt động", status_code=404)
    return success(
        data={"wallet": wallet, "adjusted": adj_tx is not None, "adjustment_transaction": adj_tx},
        message="Đã đối chiếu số dư ví",
    )
