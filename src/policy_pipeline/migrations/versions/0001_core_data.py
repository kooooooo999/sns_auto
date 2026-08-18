"""Create immutable source, normalized document, chunk, and fact tables."""

from alembic import op
import sqlalchemy as sa


revision = "0001_core_data"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "source_record",
        sa.Column("source_id", sa.String(), primary_key=True),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("publisher", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(), nullable=False),
        sa.Column("collected_at", sa.String(), nullable=False),
    )
    op.create_table(
        "normalized_document",
        sa.Column("normalized_document_id", sa.String(), primary_key=True),
        sa.Column(
            "source_id",
            sa.String(),
            sa.ForeignKey("source_record.source_id"),
            nullable=False,
        ),
        sa.Column("normalization_seq", sa.Integer(), nullable=False),
        sa.Column("source_content_hash", sa.String(), nullable=False),
        sa.Column("normalizer_version", sa.String(), nullable=False),
        sa.Column("normalized_content_hash", sa.String(), nullable=False),
        sa.Column("normalized_body_text", sa.Text(), nullable=False),
        sa.UniqueConstraint(
            "source_id",
            "normalization_seq",
            name="uq_normalized_document_source_revision",
        ),
    )
    op.create_table(
        "source_chunk",
        sa.Column("chunk_id", sa.String(), primary_key=True),
        sa.Column(
            "normalized_document_id",
            sa.String(),
            sa.ForeignKey("normalized_document.normalized_document_id"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column("locator", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_source_chunk_document_order",
        "source_chunk",
        ["normalized_document_id", "start_offset", "chunk_id"],
    )
    op.create_table(
        "verified_fact",
        sa.Column("fact_id", sa.String(), primary_key=True),
        sa.Column(
            "normalized_document_id",
            sa.String(),
            sa.ForeignKey("normalized_document.normalized_document_id"),
            nullable=False,
        ),
        sa.Column("policy_name", sa.Text(), nullable=False),
        sa.Column("verification_status", sa.String(), nullable=False),
        sa.Column("canonical_json", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("verified_fact")
    op.drop_table("source_chunk")
    op.drop_table("normalized_document")
    op.drop_table("source_record")
