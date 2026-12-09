from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import settings
from app.core.database import connect_db, close_db
from app.core.errors import AppError, app_error_handler, generic_error_handler, validation_error_handler
from app.integrations.routes import router as integrations_router
from app.integrations.service import IntegrationService, close_http_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s")
logger = logging.getLogger("integration-service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    try:
        await IntegrationService.bootstrap_startup_assets()
    except Exception as exc:
        logger.warning("Startup asset bootstrap warning: %s", exc)
    yield
    await close_http_client()
    await close_db()


app = FastAPI(
    title="FINPULSE Integration Hub Service",
    version="1.0.0",
    description="Vi dịch vụ quản lý Kho Ứng dụng tích hợp, Secret Vault mã hóa, Logo MinIO và Liên kết Đa tài khoản",
    lifespan=lifespan,
)

raw_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip() and o.strip() != "*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=raw_origins or ["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(Exception, generic_error_handler)

Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

app.include_router(integrations_router, prefix="/api/integrations", tags=["Integrations"])


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "integration-service"}
