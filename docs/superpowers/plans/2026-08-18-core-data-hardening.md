# Core Data Hardening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the second-round review gaps so direct facts point to an exact, dimension-compatible number mention and malformed source data cannot enter SQLite.

**Architecture:** The normalizer derives stable `NumberMention` records from persisted chunks; drafts select mention IDs rather than trusting an arbitrary number anywhere in a chunk. Chunking and storage enforce their invariants before writes, while SQLite receives query-shaped indexes and a per-source revision uniqueness constraint.

**Tech Stack:** Python 3.13, Pydantic 2, SQLAlchemy 2, Alembic, SQLite, pytest

**Spec:** `docs/superpowers/specs/2026-08-18-instagram-policy-content-automation-design.md`, amended by the approved second-round review disposition in this conversation.

## Global Constraints

- Keep production modules below 300 lines and split responsibilities when useful.
- Commands may write; queries remain read-only.
- Every behavior change starts with a failing regression test.
- Story, Canva, publishing, and multi-process orchestration remain out of scope.
- `collected_at` remains an offset-aware instant; preserving the original IANA timezone ID is out of scope.

---

### Task 1: Exact number mentions and field-scoped fact evidence

**Files:**
- Modify: `src/policy_pipeline/normalization/korean_numbers.py`
- Modify: `src/policy_pipeline/domain/facts.py`
- Modify: `src/policy_pipeline/application/queries/get_source.py`
- Modify: `src/policy_pipeline/cli.py`
- Test: `tests/unit/test_korean_numbers.py`
- Test: `tests/unit/test_fact_verifier.py`
- Test: `tests/integration/test_core_flow.py`

**Interfaces:**
- Produces: `NumberMention`, `number_mentions(chunk)`, and stable IDs `<chunk_id>:nNNNN`.
- Changes: `DirectFactValue.evidence_mention_ids` replaces chunk-only selection.
- Enforces: amount fields require currency mentions and duration fields require month mentions.

- [ ] Add failing tests for malformed comma grouping, terminal punctuation, stable mention IDs, incompatible dimensions, and an exact verified mention.
- [ ] Run the targeted tests and confirm failures are caused by the current permissive chunk-wide union.
- [ ] Implement strict numeric token validation and typed mentions (`currency`, `months`, `age`, `percent`, `year`, `plain`).
- [ ] Update direct verification to require every selected mention to match both the field value and its allowed dimension.
- [ ] Expose computed mentions from `GetSourceHandler` and update demo/core-flow callers.
- [ ] Run unit and integration tests until green.

### Task 2: Chunk boundary and empty-source invariants

**Files:**
- Modify: `src/policy_pipeline/normalization/chunker.py`
- Test: `tests/unit/test_chunker.py`

**Interfaces:**
- Produces: `EmptyNormalizedSource` when normalization yields no semantic units.
- Enforces: headings combine only with a plain paragraph, never a list, table, or heading.

- [ ] Add failing tests for heading-before-list, heading-before-table, and whitespace-only source input.
- [ ] Run the targeted tests and confirm the current merge/empty behavior.
- [ ] Centralize line classification and restrict heading pairing to plain paragraphs.
- [ ] Raise before `IngestSourceHandler` performs any write when the source is empty.
- [ ] Run chunker and ingest tests until green.

### Task 3: Storage integrity and deterministic latest-document queries

**Files:**
- Modify: `src/policy_pipeline/storage/source_writer.py`
- Modify: `src/policy_pipeline/storage/source_reader.py`
- Modify: `src/policy_pipeline/storage/models.py`
- Modify: `src/policy_pipeline/migrations/versions/0001_core_data.py`
- Test: `tests/integration/test_source_roundtrip.py`
- Test: `tests/integration/test_database.py`

**Interfaces:**
- Enforces: every inserted chunk belongs to the supplied document.
- Adds: unique `(source_id, normalization_seq)` and query-shaped composite indexes.

- [ ] Add failing tests for mismatched chunk ownership, uniqueness metadata, index presence, and deterministic latest ordering.
- [ ] Run targeted integration tests and confirm the missing validation/schema constraints.
- [ ] Validate chunk ownership before adding any document or chunk row.
- [ ] Add the unique constraint and composite indexes to both ORM metadata and the packaged initial migration.
- [ ] Add a document-ID tie-breaker to the latest query; concurrent writers remain unsupported and must retry at the command boundary later.
- [ ] Run storage and migration tests until green.

### Task 4: CWD-independent migration paths containing percent signs

**Files:**
- Modify: `src/policy_pipeline/migrations/__init__.py`
- Test: `tests/integration/test_database.py`
- Test: `tests/packaging/test_wheel_install.py`

**Interfaces:**
- Preserves: `upgrade_database(database: Path) -> None`.
- Enforces: a literal `%` in the SQLite URL does not enter ConfigParser interpolation syntax.

- [ ] Add a failing migration test using a `100% policy` parent directory.
- [ ] Run it and confirm `ValueError: invalid interpolation syntax`.
- [ ] Escape `%` only for Alembic configuration storage while preserving the actual filesystem path.
- [ ] Run integration and wheel-install tests until green.

### Task 5: Documentation and full verification

**Files:**
- Modify: `docs/architecture/core-data-flow.md`
- Modify: `docs/superpowers/specs/2026-08-18-instagram-policy-content-automation-design.md`

- [ ] Document mention-level evidence, field dimensions, empty-source rejection, sequential-writer scope, and packaged migration indexes.
- [ ] Run `uv run pytest -q` and require zero failures.
- [ ] Run `uv run python -m compileall -q src`.
- [ ] Run a fresh `policy-pipeline demo` database and inspect the verified result.
- [ ] Run `git diff --check` and verify every production module remains below 300 lines.
- [ ] Commit the reviewed hardening changes on `feature/core-data-pipeline`.
