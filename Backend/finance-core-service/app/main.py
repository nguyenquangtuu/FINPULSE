from prometheus_fastapi_instrumentator import Instrumentator
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import connect_db, close_db
from app.core.errors import (
    AppError,
    app_error_handler,
    http_error_handler,
    validation_error_handler,
    generic_error_handler,
)
from app.finance.routes import router as finance_router
from app.finance.repository import close_http_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s")

@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    yield
    await close_http_client()
    await close_db()

app = FastAPI(
    title="FINPULSE finance-core-service",
    version="1.0.0",
    description="Microservice tài chính cốt lõi: Giao dịch thu/chi, Ngân sách & Cảnh báo vượt ngưỡng",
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

app.include_router(finance_router, prefix="/api/finance", tags=["Finance Core"])

@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "finance-core-service"}

Instrumentator().instrument(app).expose(app, endpoint='/metrics', include_in_schema=False)
