from fastapi import APIRouter, Depends, Query, Request
from app.core import success, get_current_user, verify_partner_credentials
from app.payments.schemas import InitiatePaymentRequest, ConfirmPaymentRequest
from app.payments.service import initiate, confirm, history, partner_payment_receipts

router = APIRouter()


@router.post("/initiate")
async def initiate_endpoint(body: InitiatePaymentRequest, request: Request, user: dict = Depends(get_current_user)):
    return success(await initiate(request, user, body.student_id, body.tuition_id))


@router.post("/confirm")
async def confirm_endpoint(body: ConfirmPaymentRequest, request: Request, user: dict = Depends(get_current_user)):
    return success(await confirm(request, user, body.payment_id, body.otp_code))


@router.get("/history")
async def history_endpoint(request: Request, user: dict = Depends(get_current_user)):
    return success(await history(request, user["sub"]))


@router.get("/partner/receipts")
async def partner_receipts_endpoint(
    request: Request,
    student_id: str | None = Query(None),
    status: str | None = Query("SUCCESS"),
    limit: int = Query(50, ge=1, le=200),
    _=Depends(verify_partner_credentials),
):
    return success(
        await partner_payment_receipts(
            request=request,
            student_id=student_id,
            status_filter=status,
            limit=limit,
        )
    )
