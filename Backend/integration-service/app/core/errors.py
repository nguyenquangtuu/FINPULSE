from typing import Any

try:
    from fastapi import Request
    from fastapi.exceptions import RequestValidationError
    from fastapi.responses import JSONResponse
except ImportError:  # Graceful fallback for lightweight host tests when FastAPI is only installed in Docker/venv
    Request = Any  # type: ignore[misc,assignment]
    RequestValidationError = Exception  # type: ignore[misc,assignment]
    JSONResponse = None  # type: ignore[misc,assignment]


class AppError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code


def success(data: Any = None, message: str = "Thành công") -> dict:
    res = {"success": True, "message": message}
    if data is not None:
        res["data"] = data
    return res


async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "error": {"code": exc.code, "message": exc.message}},
    )


async def validation_error_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    msg = first.get("msg", "Dữ liệu đầu vào không hợp lệ")
    return JSONResponse(
        status_code=422,
        content={"success": False, "error": {"code": "VALIDATION_ERROR", "message": msg}},
    )


async def generic_error_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {"code": "INTERNAL_ERROR", "message": "Hệ thống gặp lỗi không mong muốn, vui lòng thử lại"},
        },
    )
