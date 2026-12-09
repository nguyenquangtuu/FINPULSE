from pydantic import BaseModel, Field


class PayTuitionRequest(BaseModel):
    tuition_id: int | None = None
    student_id: str | None = None
    semester: str | None = None
    amount: float | None = Field(default=None, gt=0)


class PartnerUpsertTuitionRequest(BaseModel):
    student_id: str = Field(..., min_length=6, max_length=10, pattern="^[0-9A-Za-z]{6,10}$")
    student_name: str = Field(..., min_length=2, max_length=255)
    major: str = Field("Công nghệ Thông tin", min_length=2, max_length=255)
    semester: str = Field(..., min_length=3, max_length=50)
    amount: float = Field(..., gt=0)
    status: str = Field("UNPAID", pattern="^(UNPAID|PAID)$")
