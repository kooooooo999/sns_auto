# Core Data Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first runnable Core MVP slice that persists immutable sources, creates versioned chunks, verifies direct and derived fact values, and exposes separate read and write application paths.

**Architecture:** Use a small Python modular monolith. Pure domain and normalization code owns invariants; `application/commands` changes state and `application/queries` performs read-only lookups. SQLAlchemy adapters persist SQLite data, while an orchestration service connects ingestion and verification without coupling domain code to the database.

**Tech Stack:** Python 3.13, uv, Pydantic 2, SQLAlchemy 2, Alembic, Typer, pytest

**Spec:** `docs/superpowers/specs/2026-08-18-instagram-policy-content-automation-design.md`

## Global Constraints

- Core MVP supports Feed only; do not create Story-specific code or feature flags.
- Keep one responsibility per module; target roughly 200 lines and split a module before it approaches 300 lines.
- State-changing application code lives under `application/commands`; read-only application code lives under `application/queries`.
- Domain and normalization functions do not import SQLAlchemy or SQLite.
- Comments explain business reasons, invariants, or non-obvious trade-offs; do not narrate syntax.
- SQLite uses WAL mode and foreign-key enforcement.
- Source snapshots, normalized documents, and chunks are immutable after insertion.
- LLM-facing evidence selects chunk IDs; production code derives offsets and quotes.
- Derived values execute only versioned, allow-listed formula IDs.
- Every production behavior is introduced by a failing test first.
- The implemented data flow is documented in `docs/architecture/core-data-flow.md`.

## File Structure

```text
pyproject.toml
alembic.ini
.gitignore
src/policy_pipeline/
├─ __init__.py
├─ config.py
├─ db.py
├─ domain/
│  ├─ source.py
│  └─ facts.py
├─ normalization/
│  ├─ chunker.py
│  └─ korean_numbers.py
├─ application/
│  ├─ commands/
│  │  ├─ ingest_source.py
│  │  └─ verify_fact.py
│  └─ queries/
│     ├─ get_source.py
│     └─ get_fact.py
├─ storage/
│  ├─ models.py
│  ├─ source_reader.py
│  ├─ source_writer.py
│  ├─ fact_reader.py
│  └─ fact_writer.py
└─ cli.py
alembic/versions/0001_core_data.py
tests/
├─ conftest.py
├─ architecture/
│  └─ test_boundaries.py
├─ unit/
│  ├─ test_chunker.py
│  ├─ test_korean_numbers.py
│  └─ test_fact_verifier.py
└─ integration/
   ├─ test_database.py
   ├─ test_source_roundtrip.py
   ├─ test_core_flow.py
   └─ test_cli.py
docs/architecture/core-data-flow.md
```

---

### Task 1: Project foundation and SQLite invariants

**Files:**
- Create: `pyproject.toml`
- Create: `src/policy_pipeline/__init__.py`
- Create: `src/policy_pipeline/config.py`
- Create: `src/policy_pipeline/db.py`
- Create: `tests/conftest.py`
- Test: `tests/integration/test_database.py`

**Interfaces:**
- Produces: `Settings(database_url: str)`, `create_engine_with_pragmas(database_url: str) -> Engine`, `session_factory(engine: Engine) -> sessionmaker[Session]`

- [ ] **Step 1: Add the project metadata and a failing database test**

```python
def test_sqlite_connections_enable_wal_and_foreign_keys(tmp_path):
    engine = create_engine_with_pragmas(f"sqlite:///{tmp_path / 'core.db'}")

    with engine.connect() as connection:
        journal_mode = connection.exec_driver_sql("PRAGMA journal_mode").scalar_one()
        foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()

    assert journal_mode.lower() == "wal"
    assert foreign_keys == 1
```

- [ ] **Step 2: Run the test and verify RED**

Run: `uv sync --dev && uv run pytest tests/integration/test_database.py -v`

Expected: FAIL because `policy_pipeline.db` does not exist.

- [ ] **Step 3: Implement the minimal engine factory**

```python
def create_engine_with_pragmas(database_url: str) -> Engine:
    engine = create_engine(database_url)

    @event.listens_for(engine, "connect")
    def set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        # WAL makes a local reader wait less often while a command is committing.
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine
```

- [ ] **Step 4: Run the database test and full suite**

Run: `uv run pytest -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```text
git add pyproject.toml src/policy_pipeline tests
git commit -m "build: initialize Python data core"
```

---

### Task 2: Immutable source and normalized-document storage

**Files:**
- Create: `src/policy_pipeline/domain/source.py`
- Create: `src/policy_pipeline/storage/models.py`
- Create: `src/policy_pipeline/storage/source_writer.py`
- Create: `src/policy_pipeline/storage/source_reader.py`
- Create: `alembic.ini`
- Create: `alembic/env.py`
- Create: `alembic/versions/0001_core_data.py`
- Test: `tests/integration/test_source_roundtrip.py`

**Interfaces:**
- Produces: `SourceSnapshot`, `NormalizedDocument`, `SourceChunk`
- Produces: `SourceWriter.insert_snapshot(snapshot)`, `SourceWriter.insert_document(document, chunks)`
- Produces: `SourceReader.get_snapshot(source_id)`, `SourceReader.get_document(normalized_document_id)`, `SourceReader.list_chunks(normalized_document_id)`

- [ ] **Step 1: Write a failing immutable round-trip test**

```python
def test_source_roundtrip_preserves_document_and_chunk_identity(db_session):
    writer = SourceWriter(db_session)
    reader = SourceReader(db_session)
    snapshot = SourceSnapshot(
        source_id="src_001",
        url="https://example.go.kr/policy/1",
        publisher="기관명",
        source_type="official",
        body_text="지원금은 월 50만 원이다.",
        content_hash="sha256:raw",
        collected_at=datetime(2026, 8, 18, tzinfo=SEOUL),
    )
    document = NormalizedDocument(
        normalized_document_id="ndoc_src_001_v1",
        source_id="src_001",
        source_content_hash="sha256:raw",
        normalizer_version="ko-policy-normalizer-v1",
        normalized_content_hash="sha256:normalized",
        normalized_body_text="지원금은 월 50만 원이다.",
    )
    chunk = SourceChunk(
        chunk_id="raw:v1:s0001",
        normalized_document_id=document.normalized_document_id,
        kind="sentence",
        text=document.normalized_body_text,
        start_offset=0,
        end_offset=15,
    )

    writer.insert_snapshot(snapshot)
    writer.insert_document(document, [chunk])
    db_session.commit()

    assert reader.get_snapshot("src_001") == snapshot
    assert reader.list_chunks(document.normalized_document_id) == [chunk]
```

- [ ] **Step 2: Run the test and verify RED**

Run: `uv run pytest tests/integration/test_source_roundtrip.py -v`

Expected: FAIL because domain models and storage adapters do not exist.

- [ ] **Step 3: Implement domain models, tables, migration, and separate adapters**

Use frozen Pydantic models for immutable data contracts. Add unique primary keys for `source_record`, `normalized_document`, and `source_chunk`; add foreign keys from document to source and chunk to document. `SourceWriter` contains `INSERT` operations only, while `SourceReader` contains `SELECT` operations only.

```python
class SourceSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)
    source_id: str
    url: HttpUrl
    publisher: str
    source_type: Literal["official", "local_government", "news", "other"]
    body_text: str
    content_hash: str
    collected_at: datetime
```

- [ ] **Step 4: Add an immutability conflict test**

```python
def test_reusing_source_id_with_different_bytes_is_rejected(db_session):
    writer = SourceWriter(db_session)
    writer.insert_snapshot(make_snapshot(source_id="src_001", content_hash="sha256:a"))
    db_session.commit()

    with pytest.raises(ImmutableRecordConflict):
        writer.insert_snapshot(make_snapshot(source_id="src_001", content_hash="sha256:b"))
```

- [ ] **Step 5: Run focused and full tests**

Run: `uv run pytest tests/integration/test_source_roundtrip.py -v && uv run pytest -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```text
git add alembic.ini alembic src/policy_pipeline/domain/source.py src/policy_pipeline/storage tests
git commit -m "feat: persist immutable source versions"
```

---

### Task 3: Deterministic normalization and chunk selection

**Files:**
- Create: `src/policy_pipeline/normalization/chunker.py`
- Create: `src/policy_pipeline/application/commands/ingest_source.py`
- Create: `src/policy_pipeline/application/queries/get_source.py`
- Test: `tests/unit/test_chunker.py`
- Modify: `tests/integration/test_source_roundtrip.py`

**Interfaces:**
- Consumes: `SourceSnapshot`, `SourceWriter`, `SourceReader`
- Produces: `ChunkingResult(document: NormalizedDocument, chunks: tuple[SourceChunk, ...])`
- Produces: `PolicyChunker.chunk(snapshot, normalizer_version) -> ChunkingResult`
- Produces: `IngestSourceHandler.handle(command: IngestSource) -> IngestedSource`
- Produces: `GetSourceHandler.handle(source_id: str) -> SourceView | None`

- [ ] **Step 1: Write failing chunk identity tests**

```python
def test_same_source_and_normalizer_produce_same_chunk_ids():
    first = chunker.chunk(snapshot, "ko-policy-normalizer-v1")
    second = chunker.chunk(snapshot, "ko-policy-normalizer-v1")

    assert [item.chunk_id for item in first.chunks] == [item.chunk_id for item in second.chunks]


def test_table_and_list_lines_keep_semantic_chunk_kinds():
    snapshot = make_snapshot(body_text="- 청년 대상\n지원 기간 | 최대 6개월")

    result = chunker.chunk(snapshot, "ko-policy-normalizer-v1")

    assert [item.kind for item in result.chunks] == ["list_item", "table_row"]
```

- [ ] **Step 2: Run the tests and verify RED**

Run: `uv run pytest tests/unit/test_chunker.py -v`

Expected: FAIL because `PolicyChunker` does not exist.

- [ ] **Step 3: Implement deterministic normalization and IDs**

Normalize CRLF to LF, Unicode to NFC, repeated horizontal whitespace to one space, and blank-line runs to one blank line. Identify list items and pipe-delimited table rows before sentence splitting. Build chunk IDs from a stable source-hash prefix, normalizer version, kind code, and one-based sequence. The system calculates offsets from the final normalized body; callers never supply them.

```python
chunk_id = f"{hash_prefix}:{version_tag}:{kind_code}{sequence:04d}"
```

- [ ] **Step 4: Add command/query separation tests**

```python
def test_ingest_command_writes_and_query_returns_a_read_model(db_session):
    command_handler = IngestSourceHandler(SourceWriter(db_session), PolicyChunker())
    query_handler = GetSourceHandler(SourceReader(db_session))

    result = command_handler.handle(IngestSource(snapshot=make_snapshot()))
    db_session.commit()
    view = query_handler.handle(result.source_id)

    assert view is not None
    assert view.normalized_document_id == result.normalized_document_id
    assert len(view.chunks) > 0
```

- [ ] **Step 5: Run focused and full tests**

Run: `uv run pytest tests/unit/test_chunker.py tests/integration/test_source_roundtrip.py -v && uv run pytest -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```text
git add src/policy_pipeline/normalization src/policy_pipeline/application tests
git commit -m "feat: normalize sources into stable chunks"
```

---

### Task 4: Direct and derived fact verification

**Files:**
- Create: `src/policy_pipeline/domain/facts.py`
- Create: `src/policy_pipeline/normalization/korean_numbers.py`
- Create: `src/policy_pipeline/application/commands/verify_fact.py`
- Test: `tests/unit/test_korean_numbers.py`
- Test: `tests/unit/test_fact_verifier.py`

**Interfaces:**
- Consumes: `SourceReader.list_chunks(normalized_document_id)`
- Produces: `numeric_values(text: str) -> set[int]`
- Produces: `FactVerifier.verify(draft: FactDraft, chunks: Mapping[str, SourceChunk]) -> VerifiedFact`
- Produces: allow-listed formula `MONTHLY_AMOUNT_X_MONTHS_V1`

- [ ] **Step 1: Write failing Korean number tests**

```python
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("월 50만 원", 500_000),
        ("월 500,000원", 500_000),
        ("월 500000원", 500_000),
    ],
)
def test_numeric_values_normalize_equivalent_amounts(text, expected):
    assert expected in numeric_values(text)
```

- [ ] **Step 2: Run and verify RED**

Run: `uv run pytest tests/unit/test_korean_numbers.py -v`

Expected: FAIL because `numeric_values` does not exist.

- [ ] **Step 3: Implement the smallest Korean number normalizer**

Support comma-separated digits and Korean `만`/`억` units required by current policy examples. Reject ambiguous mixed-unit text rather than guessing.

- [ ] **Step 4: Write failing direct and derived verification tests**

```python
def test_direct_value_must_exist_in_its_evidence_chunk():
    draft = direct_fact(value=600_000, chunk_id="raw:v1:s0001")
    chunks = {"raw:v1:s0001": make_chunk("지원금은 월 50만 원이다.")}

    with pytest.raises(DirectEvidenceMismatch):
        verifier.verify(draft, chunks)


def test_allowlisted_formula_recomputes_derived_total():
    draft = monthly_fact(monthly=500_000, months=6, total=3_000_000)

    result = verifier.verify(draft, matching_chunks())

    assert result.values["benefit.amount_max"].value == 3_000_000
    assert result.verification_status == "verified"


def test_unknown_formula_is_rejected_without_execution():
    draft = monthly_fact(formula_id="USER_PROVIDED_EXPRESSION")

    with pytest.raises(UnknownFormula):
        verifier.verify(draft, matching_chunks())
```

- [ ] **Step 5: Implement pure fact verification**

Model direct and derived values as a discriminated union. Direct values require one or more existing evidence chunk IDs and numeric equivalence. Derived values require verified inputs, an exact allow-listed formula ID, and an exact recomputation match.

```python
FORMULAS: dict[str, Callable[[Mapping[str, int]], int]] = {
    "MONTHLY_AMOUNT_X_MONTHS_V1": lambda values: (
        values["benefit.amount_per_month"] * values["benefit.duration_months"]
    )
}
```

- [ ] **Step 6: Run focused and full tests**

Run: `uv run pytest tests/unit/test_korean_numbers.py tests/unit/test_fact_verifier.py -v && uv run pytest -q`

Expected: PASS.

- [ ] **Step 7: Commit**

```text
git add src/policy_pipeline/domain src/policy_pipeline/normalization tests/unit
git commit -m "feat: verify direct and derived policy facts"
```

---

### Task 5: Verified Fact persistence and end-to-end command flow

**Files:**
- Create: `src/policy_pipeline/storage/fact_writer.py`
- Create: `src/policy_pipeline/storage/fact_reader.py`
- Create: `src/policy_pipeline/application/queries/get_fact.py`
- Modify: `src/policy_pipeline/application/commands/verify_fact.py`
- Modify: `src/policy_pipeline/storage/models.py`
- Modify: `alembic/versions/0001_core_data.py`
- Test: `tests/integration/test_core_flow.py`

**Interfaces:**
- Consumes: `FactVerifier`, `SourceReader`, `FactWriter`
- Produces: `VerifyFactHandler.handle(command: VerifyFact) -> VerifiedFact`
- Produces: `GetFactHandler.handle(fact_id: str) -> VerifiedFact | None`

- [ ] **Step 1: Write a failing full data-flow test**

```python
def test_ingest_verify_and_read_fact(db_session):
    ingested = ingest_handler(db_session).handle(IngestSource(snapshot=policy_source()))
    fact = verify_handler(db_session).handle(
        VerifyFact(
            fact_id="fact_001",
            normalized_document_id=ingested.normalized_document_id,
            draft=monthly_support_draft(ingested.chunk_ids),
        )
    )
    db_session.commit()

    loaded = GetFactHandler(FactReader(db_session)).handle(fact.fact_id)

    assert loaded == fact
    assert loaded.values["benefit.amount_max"].origin == "derived"
```

- [ ] **Step 2: Run and verify RED**

Run: `uv run pytest tests/integration/test_core_flow.py -v`

Expected: FAIL because fact persistence adapters do not exist.

- [ ] **Step 3: Implement append-only Verified Fact storage**

Store the validated fact payload as canonical JSON plus indexed identity/status columns. A reused `fact_id` with different canonical bytes raises `ImmutableRecordConflict`. Keep writes in `FactWriter` and reconstruction queries in `FactReader`.

- [ ] **Step 4: Run focused and full tests**

Run: `uv run pytest tests/integration/test_core_flow.py -v && uv run pytest -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```text
git add src/policy_pipeline/storage src/policy_pipeline/application alembic tests/integration
git commit -m "feat: persist verified facts through commands"
```

---

### Task 6: Runnable demo and implementation flow documentation

**Files:**
- Create: `.gitignore`
- Create: `src/policy_pipeline/cli.py`
- Create: `docs/architecture/core-data-flow.md`
- Modify: `pyproject.toml`
- Test: `tests/integration/test_cli.py`
- Test: `tests/architecture/test_boundaries.py`

**Interfaces:**
- Consumes: command/query handlers from Tasks 3 and 5
- Produces: `policy-pipeline init-db`, `policy-pipeline demo --database PATH`

- [ ] **Step 1: Write a failing CLI smoke test**

```python
def test_demo_command_reports_verified_fact(tmp_path):
    result = runner.invoke(
        app,
        ["demo", "--database", str(tmp_path / "demo.db")],
    )

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["verification_status"] == "verified"
    assert payload["amount_max"] == 3_000_000
```

- [ ] **Step 2: Run and verify RED**

Run: `uv run pytest tests/integration/test_cli.py -v`

Expected: FAIL because the CLI does not exist.

- [ ] **Step 3: Implement a thin CLI composition root**

The CLI creates the engine/session, runs migrations or table initialization for the local demo, invokes command handlers, then uses query handlers for output. It must not contain normalization, verification, or SQL logic.

- [ ] **Step 4: Document the implemented flow**

`docs/architecture/core-data-flow.md` must explain:

1. collector input and immutable snapshot creation;
2. deterministic normalization and system-owned offsets;
3. command/write path versus query/read path;
4. direct evidence verification and derived formula verification;
5. SQLite transaction boundaries and WAL;
6. how this slice connects next to candidate selection, Content Brief, Canva export approval, and Publisher;
7. exact local commands for tests and the demo.

- [ ] **Step 5: Run all verification**

Run: `uv run pytest -q`

Expected: all tests pass with no warnings.

Run: `uv run policy-pipeline demo --database .tmp/demo.db`

Expected: JSON output with `verification_status="verified"` and `amount_max=3000000`.

- [ ] **Step 6: Check module size and read/write boundaries**

Add architecture tests that fail if a production Python module exceeds 300 lines, if `application/queries` contains SQLAlchemy state-changing calls or SQL verbs, or if `application/commands` imports a query handler. The initial implementation expects no exception.

```python
def test_production_modules_stay_below_300_lines():
    oversized = {
        path: len(path.read_text(encoding="utf-8").splitlines())
        for path in SOURCE_ROOT.rglob("*.py")
        if len(path.read_text(encoding="utf-8").splitlines()) > 300
    }
    assert oversized == {}
```

Run: `uv run pytest tests/architecture/test_boundaries.py -v`

Expected: PASS.

- [ ] **Step 7: Commit**

```text
git add .gitignore src/policy_pipeline/cli.py docs/architecture pyproject.toml tests/integration/test_cli.py tests/architecture
git commit -m "docs: explain and demonstrate the data core flow"
```

---

## Final Verification

- [ ] Run: `uv run pytest -q`
- [ ] Run: `uv run policy-pipeline demo --database .tmp/demo.db`
- [ ] Run: `git diff --check`
- [ ] Confirm no Story-specific production module, migration, command, query, or test exists.
- [ ] Confirm every application write enters through a command handler and every application read enters through a query handler.
- [ ] Confirm `docs/architecture/core-data-flow.md` matches the implemented names and commands.
