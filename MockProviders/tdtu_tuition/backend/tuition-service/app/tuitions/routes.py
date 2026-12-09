from fastapi import APIRouter, Depends, Query
from app.core import (
    success,
    verify_internal_token,
    verify_user_or_internal,
    verify_partner_credentials,
)
from app.tuitions.schemas import PayTuitionRequest, PartnerUpsertTuitionRequest
from app.tuitions.service import (
    get_tuition,
    get_tuition_by_id,
    pay_tuition,
    list_partner_students,
    create_or_update_partner_tuition,
)

router = APIRouter()


@router.get("/students/{mssv}")
async def get_student_endpoint(mssv: str, _=Depends(verify_user_or_internal)):
    return success(await get_tuition(mssv))


@router.get("/records/{tuition_id}")
async def get_tuition_by_id_endpoint(tuition_id: int, _=Depends(verify_user_or_internal)):
    return success(await get_tuition_by_id(tuition_id))


@router.post("/pay")
async def pay_endpoint(body: PayTuitionRequest, _=Depends(verify_internal_token)):
    return success(
        await pay_tuition(
            tuition_id=body.tuition_id,
            mssv=body.student_id,
            semester=body.semester,
            amount=body.amount,
        )
    )


# --- EXTERNAL PARTNER / FINPULSE DATA SYNC & INGESTION APIS ---
@router.get("/partner/students")
async def partner_list_students_endpoint(
    limit: int = Query(50, ge=1, le=200),
    _=Depends(verify_partner_credentials),
):
    return success(await list_partner_students(limit=limit))


@router.get("/partner/students/{mssv}")
async def partner_get_student_tuition_endpoint(
    mssv: str,
    _=Depends(verify_partner_credentials),
):
    return success(await get_tuition(mssv))


@router.get("/partner/students/{mssv}/bills")
async def partner_get_student_bills_endpoint(
    mssv: str,
    _=Depends(verify_partner_credentials),
):
    data = await get_tuition(mssv)
    return success(
        {
            "student_id": data["student_id"],
            "student_name": data["student_name"],
            "major": data["major"],
            "overall_status": data["status"],
            "total_unpaid": data["total_unpaid"],
            "unpaid_count": data["unpaid_count"],
            "bills": data["tuitions"],
        }
    )


@router.post("/partner/bills")
async def partner_ingest_tuition_bill_endpoint(
    body: PartnerUpsertTuitionRequest,
    _=Depends(verify_partner_credentials),
):
    created = await create_or_update_partner_tuition(body.model_dump())
    return success(created, message="Tuition bill synced via partner API")
