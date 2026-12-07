from prometheus_fastapi_instrumentator import Instrumentator
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import connect_db, close_db
from app.core.storage import ensure_bucket_exists
from app.attachments.service import close_http_client
from app.core.errors import (
    AppError,
    app_error_handler,
    http_error_handler,
    validation_error_handler,
    generic_error_handler,
)
from app.attachments.routes import router as attachment_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s")

@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    await ensure_bucket_exists()
    yield
    await close_http_client()
    await close_db()

app = FastAPI(
    title="FINPULSE attachment-service",
    version="1.0.0",
    description="Microservice quản lý tệp đính kèm hóa đơn chứng từ & MinIO S3 Object Storage",
    lifespan=lifespan,
)

_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()] or ["http://localhost:3000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(HTTPException, http_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(Exception, generic_error_handler)

app.include_router(attachment_router, prefix="/api/attachments", tags=["Attachments"])

@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "attachment-service"}

Instrumentator().instrument(app).expose(app, endpoint='/metrics', include_in_schema=False)
