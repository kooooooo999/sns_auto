from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


SourceType = Literal["official", "local_government", "news", "other"]
ChunkKind = Literal[
    "sentence",
    "list_item",
    "table_row",
    "heading_paragraph",
    "pdf_page",
]


class ImmutableRecordConflict(ValueError):
    """An immutable identity was reused for different content."""


class ChunkDocumentMismatch(ValueError):
    """A chunk was submitted under a document it does not belong to."""


class SourceSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_id: str
    url: str
    publisher: str
    source_type: SourceType
    body_text: str
    content_hash: str
    collected_at: datetime


class NormalizedDocument(BaseModel):
    model_config = ConfigDict(frozen=True)

    normalized_document_id: str
    source_id: str
    source_content_hash: str
    normalizer_version: str
    normalized_content_hash: str
    normalized_body_text: str


class SourceChunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk_id: str
    normalized_document_id: str
    kind: ChunkKind
    text: str
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
    page: int | None = Field(default=None, ge=1)
    locator: str | None = None


class ChunkingResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    document: NormalizedDocument
    chunks: tuple[SourceChunk, ...]
