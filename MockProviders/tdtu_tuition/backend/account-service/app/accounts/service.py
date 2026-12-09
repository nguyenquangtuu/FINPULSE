from datetime import datetime, timedelta, timezone
import logging
import bcrypt
import jwt

from app.core.config import settings
from app.core.common import AppError
from app.accounts.repository import (
    find_by_username,
    find_by_id,
    deduct_balance,
    refund_balance,
    list_account_transactions,
)

logger = logging.getLogger("account_service")


def _verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except Exception:
        return False


async def login(username: str, password: str) -> dict:
    account = await find_by_username(username)
    if not account or not _verify_password(password, account["password_hash"]):
        logger.warning(f"Login failed: Invalid credentials for username '{username}'")
        raise AppError("INVALID_CREDENTIALS", "Invalid username or password", 401)

    payload = {
        "sub":      str(account["id"]),
        "username": account["username"],
        "email":    account["email"],
        "exp":      datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES),
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")
    logger.info(f"User '{username}' (id={account['id']}) logged in successfully")
    return {"access_token": token, "token_type": "bearer"}


async def get_profile(account_id: str) -> dict:
    account = await find_by_id(account_id)
    if not account:
        raise AppError("ACCOUNT_NOT_FOUND", "Account not found", 404)
    return {
        "id":        str(account["id"]),
        "username":  account["username"],
        "full_name": account["full_name"],
        "email":     account["email"],
        "phone":     account["phone"],
        "balance":   account["balance"],
    }


async def deduct(account_id: str, amount: float, transaction_id: str = "") -> dict:
    logger.info(f"Deducting {amount:,.0f} VND from account_id={account_id} (txn={transaction_id})")
    result = await deduct_balance(account_id, amount, transaction_id)
    if not result:
        logger.warning(f"Deduction rejected: Insufficient balance for account_id={account_id} (amount={amount:,.0f} VND)")
        raise AppError("INSUFFICIENT_BALANCE", "Insufficient balance", 400)
    logger.info(f"Deducted {amount:,.0f} VND successfully. New balance: {result['balance']:,.0f} VND")
    return {"balance": result["balance"]}


async def refund(account_id: str, amount: float, transaction_id: str = "") -> dict:
    logger.info(f"Refunding {amount:,.0f} VND to account_id={account_id} (Saga compensation, txn={transaction_id})")
    result = await refund_balance(account_id, amount, transaction_id)
    if not result:
        logger.error(f"Refund failed: Account not found for account_id={account_id}")
        raise AppError("ACCOUNT_NOT_FOUND", "Account not found", 404)
    logger.info(f"Refund completed successfully. Restored balance: {result['balance']:,.0f} VND")
    return {"balance": result["balance"]}


async def get_partner_account_ledger(identifier: str, limit: int = 50) -> dict:
    cleaned = (identifier or "").strip()
    account = await find_by_username(cleaned)
    if not account and cleaned.isdigit():
        account = await find_by_id(cleaned)
    if not account:
        raise AppError("ACCOUNT_NOT_FOUND", f"iBanking account '{cleaned}' not found", 404)
    txs = await list_account_transactions(account["id"], limit=limit)
    return {
        "account_id": account["id"],
        "username": account["username"],
        "full_name": account["full_name"],
        "email": account["email"],
        "phone": account["phone"],
        "balance": account["balance"],
        "currency": "VND",
        "transactions": txs,
    }
