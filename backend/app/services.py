from __future__ import annotations

from functools import lru_cache

from .core.config import get_settings
from .db.database import Database


@lru_cache(maxsize=1)
def get_database() -> Database:
    settings = get_settings()
    database = Database(settings.database_path)
    database.initialize()
    return database

