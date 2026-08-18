from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass

from policy_pipeline.domain.source import (
    ChunkKind,
    ChunkingResult,
    NormalizedDocument,
    SourceChunk,
    SourceSnapshot,
)


_LIST_PATTERN = re.compile(r"^(?:[-*•]|\d+[.)])\s+")
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?。！？])\s+")
_HORIZONTAL_SPACE = re.compile(r"[ \t]+")
_KIND_CODE: dict[ChunkKind, str] = {
    "sentence": "s",
    "list_item": "l",
    "table_row": "t",
    "heading_paragraph": "h",
    "pdf_page": "p",
}


@dataclass(frozen=True)
class _SemanticUnit:
    kind: ChunkKind
    text: str
    page: int | None = None


class EmptyNormalizedSource(ValueError):
    """A fetched page contains no usable evidence after normalization."""


class PolicyChunker:
    """Turn one immutable source snapshot into reproducible evidence chunks."""

    def chunk(
        self,
        snapshot: SourceSnapshot,
        normalizer_version: str,
    ) -> ChunkingResult:
        units = _semantic_units(snapshot.body_text)
        if not units:
            raise EmptyNormalizedSource("source has no semantic content")
        normalized_body = "\n".join(unit.text for unit in units)
        document_id = _document_id(snapshot.source_id, normalizer_version)
        counters: dict[ChunkKind, int] = defaultdict(int)
        chunks: list[SourceChunk] = []
        cursor = 0

        for unit in units:
            kind = unit.kind
            text = unit.text
            start_offset = normalized_body.index(text, cursor)
            end_offset = start_offset + len(text)
            counters[kind] += 1
            chunks.append(
                SourceChunk(
                    chunk_id=_chunk_id(
                        document_id,
                        kind,
                        counters[kind],
                    ),
                    normalized_document_id=document_id,
                    kind=kind,
                    text=text,
                    start_offset=start_offset,
                    end_offset=end_offset,
                    page=unit.page,
                )
            )
            cursor = end_offset

        document = NormalizedDocument(
            normalized_document_id=document_id,
            source_id=snapshot.source_id,
            source_content_hash=snapshot.content_hash,
            normalizer_version=normalizer_version,
            normalized_content_hash=_sha256(normalized_body),
            normalized_body_text=normalized_body,
        )
        return ChunkingResult(document=document, chunks=tuple(chunks))


def _semantic_units(body_text: str) -> list[_SemanticUnit]:
    normalized = unicodedata.normalize("NFC", body_text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    pages = normalized.split("\f")
    if len(pages) > 1:
        return [
            _SemanticUnit("pdf_page", normalized_page, page_number)
            for page_number, page in enumerate(pages, start=1)
            if (normalized_page := _normalize_block(page))
        ]

    lines = [_normalize_line(line) for line in normalized.split("\n")]
    lines = [line for line in lines if line]
    units: list[_SemanticUnit] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        kind = _line_kind(line)
        if kind == "heading_paragraph":
            next_is_paragraph = (
                index + 1 < len(lines)
                and _line_kind(lines[index + 1]) == "sentence"
            )
            if next_is_paragraph:
                units.append(
                    _SemanticUnit(
                        "heading_paragraph",
                        f"{line}\n{lines[index + 1]}",
                    )
                )
                index += 2
            else:
                units.append(_SemanticUnit("heading_paragraph", line))
                index += 1
            continue
        if kind in ("list_item", "table_row"):
            units.append(_SemanticUnit(kind, line))
        else:
            units.extend(
                _SemanticUnit("sentence", part) for part in _split_sentences(line)
            )
        index += 1
    return units


def _line_kind(line: str) -> ChunkKind:
    if line.startswith("#"):
        return "heading_paragraph"
    if _LIST_PATTERN.match(line):
        return "list_item"
    if "|" in line:
        return "table_row"
    return "sentence"


def _normalize_line(text: str) -> str:
    return _HORIZONTAL_SPACE.sub(" ", text.strip())


def _normalize_block(text: str) -> str:
    return "\n".join(
        line for raw_line in text.split("\n") if (line := _normalize_line(raw_line))
    )


def _split_sentences(line: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_BOUNDARY.split(line) if part.strip()]


def _chunk_id(
    normalized_document_id: str,
    kind: ChunkKind,
    sequence: int,
) -> str:
    return f"{normalized_document_id}:{_KIND_CODE[kind]}{sequence:04d}"


def _document_id(source_id: str, normalizer_version: str) -> str:
    # Hash both complete identities. A suffix such as `v1` is not unique across
    # normalizer implementations, and identical mirrored pages need distinct IDs.
    identity = json.dumps(
        [source_id, normalizer_version],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f"ndoc_{hashlib.sha256(identity.encode('utf-8')).hexdigest()}"


def _sha256(text: str) -> str:
    # Hash the exact normalized bytes so evidence remains reproducible.
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"
