# Core 데이터 파이프라인 구현 흐름

이 문서는 현재 구현된 첫 번째 Core MVP 수직 슬라이스가 데이터를 어떻게 쓰고 읽는지 설명한다. 대상 범위는 `공식 원문 snapshot → 정규화 문서 → chunk → Verified Fact`이며, Story·Canva·Instagram 게시 코드는 아직 포함하지 않는다.

## 1. 현재 구현된 흐름

```text
SourceSnapshot
    │  IngestSource command
    ▼
PolicyChunker
    ├─ NormalizedDocument
    └─ SourceChunk[]
            │
            ▼
   SourceWriter ── SQLite WAL
            │
            │  VerifyFact command
            ▼
      SourceReader
            │ persisted chunk만 전달
            ▼
       FactVerifier
    ├─ 직접값: 숫자 mention·단위·근접 문맥 역검증
    └─ 파생값: 허용된 formula 재계산
            │
            ▼
       FactWriter ── SQLite WAL
            │
            ▼
       FactReader → VerifiedFact
```

LLM이나 외부 호출자는 시스템이 제시한 `mention_id`를 고른다. mention ID는 `chunk_id`와 chunk 안의 숫자 순서로 결정되며 값, 단위 차원, quote, 문자 offset은 시스템이 다시 계산한다. `VerifyFactHandler`는 DB에 저장된 chunk만 읽어서 같은 mention을 재현하므로 외부 입력이 숫자나 offset을 임의로 바꿀 수 없다.

## 2. 쓰기 경로

상태를 바꾸는 코드는 `src/policy_pipeline/application/commands/`에만 둔다.

### `IngestSourceHandler`

1. `SourceSnapshot`을 받는다.
2. `PolicyChunker`가 NFC 정규화, 줄바꿈 통일, 공백 정리를 수행한다.
3. 목록, 표 행, 제목+일반 문단, PDF 페이지, 일반 문장을 구분한다. 제목 뒤의 목록·표는 제목에 합치지 않는다.
4. `source_id`와 전체 normalizer 식별자로 문서 ID를 만들고, 그 문서 ID·chunk 종류·표시 순서로 전역에서 충돌하지 않는 `chunk_id`를 만든다.
5. 시스템이 최종 정규화 본문에서 `start_offset`과 `end_offset`을 계산한다.
6. `SourceWriter`가 snapshot, document, chunk를 같은 트랜잭션에 저장한다.

정규화 후 의미 있는 chunk가 하나도 없으면 `EmptyNormalizedSource`로 저장 전에 차단한다. 같은 명령을 다시 실행했을 때 바이트가 같으면 성공으로 취급한다. 같은 ID에 다른 내용이 들어오면 `ImmutableRecordConflict`로 차단하고, document와 소유자가 다른 chunk도 row를 쓰기 전에 거부한다. 호출자가 `commit()`하기 전까지 트랜잭션은 확정되지 않는다.

### `VerifyFactHandler`

1. `FactDraft`의 `normalized_document_id`로 저장된 chunk를 조회한다.
2. 직접값은 지정된 mention이 실제로 존재하고 값과 필드별 단위 차원이 일치하는지 확인한다.
3. 월액처럼 같은 단위의 역할이 여럿일 수 있는 필드는 mention 주변의 `월/매월` 같은 제한된 문맥도 확인한다.
4. 파생값은 검증을 마친 입력 필드만 사용한다.
5. `MONTHLY_AMOUNT_X_MONTHS_V1`처럼 등록된 formula ID만 실행한다.
6. 재계산값과 draft 값이 같을 때만 `VerifiedFact`를 만든다.
7. `FactWriter`가 canonical JSON을 append-only 방식으로 저장한다.

현재 숫자 정규화기는 쉼표 숫자와 `만`, `억` 단위를 지원한다. 규칙에 없는 복합 표기는 추측하지 않고 `UnsupportedNumberFormat`으로 중단한다.

파생값을 다른 파생값의 입력으로 사용하는 연쇄 수식은 아직 지원하지 않는다. 입력 의존성 위상 정렬을 구현하기 전까지는 `FormulaInputMismatch`로 명시적으로 차단하므로, 필드 삽입 순서에 따라 검증 결과가 달라지지 않는다.

## 3. 읽기 경로

읽기 전용 코드는 `src/policy_pipeline/application/queries/`에 둔다.

- `GetSourceHandler`: snapshot, 현재 정규화 문서, chunk와 시스템 생성 number mention을 `SourceView`로 반환한다.
- `GetFactHandler`: 저장된 canonical JSON을 불변 `VerifiedFact`로 복원한다.

Query 모듈은 SQLAlchemy의 `add`, `delete`, `flush`, `commit`, `rollback`을 호출할 수 없다. Command가 Query handler를 import하는 것도 금지된다. 이 경계는 `tests/architecture/test_boundaries.py`가 검사한다.

Command 안에서 사실 검증을 위해 `SourceReader` 저장소 adapter를 사용하는 것은 허용한다. 이는 상태를 바꾸지 않는 입력 조회이며, 외부 Query handler에 의존하는 것은 아니다.

## 4. SQLite와 migration

모든 SQLite 연결은 다음 규칙을 사용한다.

- `PRAGMA journal_mode=WAL`: 쓰기 중에도 로컬 읽기의 대기 시간을 줄인다.
- `PRAGMA foreign_keys=ON`: document→source, chunk→document, fact→document 관계를 강제한다.
- application handler는 자동 commit하지 않는다. composition root가 성공 시 commit하고 실패 시 rollback한다.
- `(source_id, normalization_seq)`는 UNIQUE이고 최신 문서는 revision과 문서 ID로 결정적으로 정렬한다. MVP writer는 사람 트리거 순차 실행만 지원한다.
- chunk 조회는 `(normalized_document_id, start_offset, chunk_id)` 복합 인덱스를 사용한다.
- 배포 스키마는 package에 포함된 `src/policy_pipeline/migrations/versions/0001_core_data.py`가 생성한다.

마이그레이션 설정과 revision은 Python package 안에 함께 배포된다. 따라서 editable 설치나 프로젝트 루트의 현재 작업 디렉터리에 의존하지 않고, 설치된 wheel의 `policy_pipeline.migrations.upgrade_database()`로 같은 스키마를 준비한다.

현재 테이블은 `source_record`, `normalized_document`, `source_chunk`, `verified_fact`다.

## 5. 로컬 실행

PowerShell에서 프로젝트 루트 기준으로 실행한다.

```powershell
$env:UV_CACHE_DIR='.uv-cache'
uv sync --dev
uv run pytest -q
uv run policy-pipeline demo --database .tmp/demo.db
```

마지막 명령은 예시 정책을 수집·정규화·검증·저장한 뒤 읽기 경로로 다시 조회한다. 출력의 핵심 값은 다음과 같다.

```json
{
  "verification_status": "verified",
  "amount_max": 3000000
}
```

빈 DB만 준비하려면 다음 명령을 사용한다.

```powershell
uv run policy-pipeline init-db --database .tmp/policy.db
```

## 6. 다음 단계와 연결

현재 `VerifiedFact` 이후에는 다음 순서로 기능을 붙인다.

```text
VerifiedFact
→ Candidate Filter와 사람의 주제 선택
→ Content Brief
→ 7장 카드 문안과 final_caption.txt
→ Canva PNG export
→ 순서가 고정된 feed manifest 승인
→ 게시 직전 출처·마감일·hash 검사
→ R2 staging과 Meta Feed 게시
→ 인사이트·댓글 원시 데이터 수집
```

다음 구현 단계는 Candidate Filter와 Content Brief다. 이 단계도 Verified Fact를 읽는 Query와 선택 결과를 저장하는 Command를 나눠 추가한다. Canva와 Publisher는 데이터 코어의 불변 ID와 hash를 소비하지만 원문·근거 row를 직접 수정하지 않는다.

Story는 피드 30개와 Publisher 안정화 조건을 만족한 뒤 별도 단계로 구현한다. 현재 production package에는 Story module, migration, command, query 또는 feature flag가 없다.
