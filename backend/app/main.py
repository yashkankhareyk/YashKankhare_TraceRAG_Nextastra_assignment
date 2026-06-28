from __future__ import annotations

import importlib.util
import shutil
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .core.config import get_settings
from .core.errors import AppError, app_error_handler, unhandled_error_handler
from .core.logging import configure_logging
from .services import get_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    get_database()
    yield


configure_logging()
settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Multimodal RAG with inspectable document and web citations.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request.state.request_id = request.headers.get("X-Request-ID", f"req_{uuid4().hex}")
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response


@app.get("/health/live", tags=["health"])
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", tags=["metadata"])
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "status": "running",
        "health": "/health/ready",
        "docs": "/docs",
    }


@app.get("/health/ready", tags=["health"])
def readiness() -> dict:
    checks = {
        "database": settings.database_path.exists(),
        "data_directory": settings.data_dir.exists(),
        "openrouter": bool(settings.openrouter_api_key),
        "tesseract": bool(settings.tesseract_cmd or shutil.which("tesseract")),
        "chromadb_package": importlib.util.find_spec("chromadb") is not None,
        "fastembed_package": importlib.util.find_spec("fastembed") is not None,
    }
    return {
        "status": "ready" if checks["database"] and checks["data_directory"] else "degraded",
        "checks": checks,
        "model": settings.llm_model,
        "embedding_model": settings.embedding_model,
    }


from .api import router as api_router  # noqa: E402

app.include_router(api_router, prefix=settings.api_prefix)
