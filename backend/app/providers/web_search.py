from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

import httpx

from ..core.config import get_settings

logger = logging.getLogger(__name__)


class WebSearchProvider:
    def __init__(self) -> None:
        self.settings = get_settings()

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        if self.settings.tavily_api_key:
            return self._tavily(query, limit)
        return self._ddgs(query, limit)

    def _tavily(self, query: str, limit: int) -> list[dict[str, Any]]:
        response = httpx.post(
            "https://api.tavily.com/search",
            json={
                "api_key": self.settings.tavily_api_key,
                "query": query,
                "search_depth": "basic",
                "max_results": limit,
                "include_answer": False,
                "include_raw_content": False,
            },
            timeout=20,
        )
        response.raise_for_status()
        return [
            {
                "title": item.get("title") or item.get("url"),
                "url": item["url"],
                "text": item.get("content", ""),
                "score": float(item.get("score", 0.0)),
                "retrieved_at": datetime.now(UTC).isoformat(),
            }
            for item in response.json().get("results", [])
        ]

    def _ddgs(self, query: str, limit: int) -> list[dict[str, Any]]:
        try:
            from ddgs import DDGS

            results = DDGS().text(query, max_results=limit)
            now = datetime.now(UTC).isoformat()
            return [
                {
                    "title": item.get("title") or item.get("href"),
                    "url": item.get("href"),
                    "text": item.get("body", ""),
                    "score": 0.5,
                    "retrieved_at": now,
                }
                for item in results
                if item.get("href")
            ]
        except Exception as exc:
            logger.warning("No web search result available: %s", exc)
            return []


_provider: WebSearchProvider | None = None


def get_web_search() -> WebSearchProvider:
    global _provider
    if _provider is None:
        _provider = WebSearchProvider()
    return _provider

