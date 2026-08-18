from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import defaultdict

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


class PolicyChunker:
    """Turn one immutable source snapshot into reproducible evidence chunks."""

    def chunk(
        self,
        snapshot: SourceSnapshot,
        normalizer_version: str,
    ) -> ChunkingResult:
        units = _semantic_units(snapshot.body_text)
        normalized_body = "\n".join(text for _, text in units)
        document_id = f"ndoc_{snapshot.source_id}_{_version_tag(normalizer_version)}"
        counters: dict[ChunkKind, int] = defaultdict(int)
        chunks: list[SourceChunk] = []
        cursor = 0

        for kind, text in units:
            start_offset = normalized_body.index(text, cursor)
            end_offset = start_offset + len(text)
            counters[kind] += 1
            chunks.append(
                SourceChunk(
                    chunk_id=_chunk_id(
                        snapshot.content_hash,
                        normalizer_version,
                        kind,
                        counters[kind],
                    ),
                    normalized_document_id=document_id,
                    kind=kind,
                    text=text,
                    start_offset=start_offset,
                    end_offset=end_offset,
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


def _semantic_units(body_text: str) -> list[tuple[ChunkKind, str]]:
    normalized = unicodedata.normalize("NFC", body_text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    pages = normalized.split("\f")
    if len(pages) > 1:
        return [
            ("pdf_page", _normalize_block(page))
            for page in pages
            if _normalize_block(page)
        ]

    lines = [_normalize_line(line) for line in normalized.split("\n")]
    lines = [line for line in lines if line]
    units: list[tuple[ChunkKind, str]] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("#") and index + 1 < len(lines):
            units.append(("heading_paragraph", f"{line}\n{lines[index + 1]}"))
            index += 2
            continue
        if _LIST_PATTERN.match(line):
            units.append(("list_item", line))
        elif "|" in line:
            units.append(("table_row", line))
        else:
            units.extend(("sentence", part) for part in _split_sentences(line))
        index += 1
    return units


def _normalize_line(text: str) -> str:
    return _HORIZONTAL_SPACE.sub(" ", text.strip())


def _normalize_block(text: str) -> str:
    return "\n".join(
        line for raw_line in text.split("\n") if (line := _normalize_line(raw_line))
    )


def _split_sentences(line: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_BOUNDARY.split(line) if part.strip()]


def _chunk_id(
    content_hash: str,
    normalizer_version: str,
    kind: ChunkKind,
    sequence: int,
) -> str:
    hash_prefix = content_hash.removeprefix("sha256:")[:12]
    return (
        f"{hash_prefix}:{_version_tag(normalizer_version)}:"
        f"{_KIND_CODE[kind]}{sequence:04d}"
    )


def _version_tag(normalizer_version: str) -> str:
    return normalizer_version.rsplit("-", maxsplit=1)[-1]


def _sha256(text: str) -> str:
    # Hash the exact normalized bytes so evidence remains reproducible.
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"
