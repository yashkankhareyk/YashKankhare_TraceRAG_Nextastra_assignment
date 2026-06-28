from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "TraceRAG Studio")
    app_env: str = os.getenv("APP_ENV", "development")
    api_prefix: str = os.getenv("API_PREFIX", "/api/v1")
    frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "http://127.0.0.1:5173")
    frontend_origins: str = os.getenv("FRONTEND_ORIGINS", "")
    data_dir: Path = Path(os.getenv("DATA_DIR", "./runtime")).resolve()
    database_path: Path = Path(os.getenv("DATABASE_PATH", "./runtime/tracerag.db")).resolve()
    chroma_path: Path = Path(os.getenv("CHROMA_PATH", "./runtime/chroma")).resolve()
    max_file_mb: int = int(os.getenv("MAX_FILE_MB", "25"))
    max_batch_mb: int = int(os.getenv("MAX_BATCH_MB", "100"))
    max_files_per_batch: int = int(os.getenv("MAX_FILES_PER_BATCH", "20"))
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    openrouter_base_url: str = os.getenv(
        "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
    ).rstrip("/")
    llm_model: str = os.getenv("LLM_MODEL", "google/gemma-4-31b-it:free")
    llm_fallback_model: str = os.getenv("LLM_FALLBACK_MODEL", "openrouter/free")
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "90"))
    tavily_api_key: str = os.getenv("TAVILY_API_KEY", "")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    embedding_device: str = os.getenv("EMBEDDING_DEVICE", "cpu")
    use_hash_embeddings: bool = _bool("USE_HASH_EMBEDDINGS", False)
    tesseract_cmd: str = os.getenv("TESSERACT_CMD", "")

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def derived_dir(self) -> Path:
        return self.data_dir / "derived"

    @property
    def artifacts_dir(self) -> Path:
        return self.data_dir / "artifacts"

    @property
    def allowed_origins(self) -> list[str]:
        configured = [
            origin.strip()
            for origin in self.frontend_origins.split(",")
            if origin.strip()
        ]
        return list(
            {
                *configured,
                self.frontend_origin,
                "http://localhost:5173",
                "http://127.0.0.1:5173",
            }
        )

    def ensure_directories(self) -> None:
        for path in (
            self.data_dir,
            self.database_path.parent,
            self.chroma_path,
            self.uploads_dir,
            self.derived_dir,
            self.artifacts_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
