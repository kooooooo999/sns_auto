from __future__ import annotations

from sqlalchemy import ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class SourceRecordRow(Base):
    __tablename__ = "source_record"

    source_id: Mapped[str] = mapped_column(String, primary_key=True)
    url: Mapped[str] = mapped_column(Text)
    publisher: Mapped[str] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(String)
    body_text: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String)
    collected_at: Mapped[str] = mapped_column(String)


class NormalizedDocumentRow(Base):
    __tablename__ = "normalized_document"
    __table_args__ = (
        UniqueConstraint(
            "source_id",
            "normalization_seq",
            name="uq_normalized_document_source_revision",
        ),
    )

    normalized_document_id: Mapped[str] = mapped_column(String, primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("source_record.source_id"))
    normalization_seq: Mapped[int] = mapped_column(Integer)
    source_content_hash: Mapped[str] = mapped_column(String)
    normalizer_version: Mapped[str] = mapped_column(String)
    normalized_content_hash: Mapped[str] = mapped_column(String)
    normalized_body_text: Mapped[str] = mapped_column(Text)


class SourceChunkRow(Base):
    __tablename__ = "source_chunk"
    __table_args__ = (
        Index(
            "ix_source_chunk_document_order",
            "normalized_document_id",
            "start_offset",
            "chunk_id",
        ),
    )

    chunk_id: Mapped[str] = mapped_column(String, primary_key=True)
    normalized_document_id: Mapped[str] = mapped_column(
        ForeignKey("normalized_document.normalized_document_id")
    )
    kind: Mapped[str] = mapped_column(String)
    text: Mapped[str] = mapped_column(Text)
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    locator: Mapped[str | None] = mapped_column(Text, nullable=True)


class VerifiedFactRow(Base):
    __tablename__ = "verified_fact"

    fact_id: Mapped[str] = mapped_column(String, primary_key=True)
    normalized_document_id: Mapped[str] = mapped_column(
        ForeignKey("normalized_document.normalized_document_id")
    )
    policy_name: Mapped[str] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String)
    canonical_json: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String)
