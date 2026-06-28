from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

QueryMode = Literal["local", "web", "hybrid", "auto"]
ArtifactFormat = Literal["md", "txt", "json", "csv", "docx", "pdf"]


class CollectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)


class ConversationCreate(BaseModel):
    collection_id: str
    title: str = Field(default="New conversation", min_length=1, max_length=160)


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
    mode: QueryMode = "auto"
    document_ids: list[str] = Field(default_factory=list)


class ArtifactCreate(BaseModel):
    conversation_id: str
    message_id: str
    title: str = Field(min_length=1, max_length=180)
    format: ArtifactFormat
    instructions: str = Field(default="", max_length=5_000)


class ArtifactRefine(BaseModel):
    prompt: str = Field(min_length=1, max_length=5_000)


class Citation(BaseModel):
    id: str
    source_type: Literal["document", "web"]
    label: str
    excerpt: str
    document_id: str | None = None
    document_name: str | None = None
    page: int | None = None
    sheet: str | None = None
    rows: str | None = None
    url: str | None = None
    title: str | None = None
    retrieved_at: str | None = None


class Evidence(BaseModel):
    id: str
    source_type: Literal["document", "web"]
    text: str
    score: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphState(BaseModel):
    run_id: str
    conversation_id: str
    message_id: str
    collection_id: str
    query: str
    mode: QueryMode
    document_ids: list[str] = Field(default_factory=list)
    rewritten_query: str = ""
    evidence: list[Evidence] = Field(default_factory=list)
    answer: str = ""
    citations: list[Citation] = Field(default_factory=list)
    trace: dict[str, Any] = Field(default_factory=dict)

