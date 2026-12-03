import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import settings
from app.core.database import connect_db, close_db
from app.core.storage import ensure_bucket_exists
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
    ensure_bucket_exists()
    yield
    await close_db()

app = FastAPI(
    title="FINPULSE attachment-service",
    version="1.0.0",
    description="Microservice quản lý tệp đính kèm hóa đơn chứng từ & MinIO S3 Object Storage",
    lifespan=lifespan,
)

Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(app, include_in_schema=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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
