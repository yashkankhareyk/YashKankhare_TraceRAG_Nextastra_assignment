from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .parsers import ExtractedUnit


@dataclass
class ChunkDraft:
    text: str
    modality: str
    token_count: int
    metadata: dict[str, Any]


def _tokens(text: str) -> int:
    return max(1, int(len(re.findall(r"\S+", text)) * 1.33))


def chunk_units(
    units: list[ExtractedUnit], *, target_tokens: int = 750, overlap_tokens: int = 90
) -> list[ChunkDraft]:
    chunks: list[ChunkDraft] = []
    for unit in units:
        text = re.sub(r"\n{3,}", "\n\n", unit.text).strip()
        if not text:
            continue
        if unit.modality in {"table", "image"} or _tokens(text) <= target_tokens:
            chunks.append(
                ChunkDraft(
                    text=text,
                    modality=unit.modality,
                    token_count=_tokens(text),
                    metadata=dict(unit.metadata),
                )
            )
            continue

        words = text.split()
        window_words = max(100, int(target_tokens / 1.33))
        overlap_words = max(20, int(overlap_tokens / 1.33))
        start = 0
        part = 1
        while start < len(words):
            segment = " ".join(words[start : start + window_words])
            metadata = {**unit.metadata, "part": part}
            chunks.append(
                ChunkDraft(
                    text=segment,
                    modality=unit.modality,
                    token_count=_tokens(segment),
                    metadata=metadata,
                )
            )
            if start + window_words >= len(words):
                break
            start += window_words - overlap_words
            part += 1
    return chunks

