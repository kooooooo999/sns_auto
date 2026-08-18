# Candidate Filter와 Content Brief 설계

## 1. 목적

검증된 정책 사실 중 20~30대가 실제로 행동할 수 있는 후보를 규칙으로 좁히고, 사람이 최대 5개 중 하나를 선택한 뒤 사실·출처에 고정된 Content Brief 초안을 만든다.

이 단계는 조회수 예측이나 LLM 점수를 사용하지 않는다. 필터 결과, 탈락 사유, 사람의 선택, Brief 생성 결과를 SQLite에 감사 가능하게 남긴다. DB 트랜잭션 자체가 실패한 기술 오류는 별도의 JSONL 실행 로그에 남긴다.

## 2. 범위

포함 범위는 다음과 같다.

- 후보 평가에 필요한 최소 Verified Fact 메타데이터와 검증
- 시스템 생성 Date Mention과 연령 Number Mention
- 하드 필터, exact fingerprint 중복 제거, 최대 5개 추천
- CLI 기반 사람 선택·제외
- 사실과 출처에 고정된 `needs_editorial` Content Brief v1
- 성공한 Command와 정상적인 필터·결정 결과의 DB 감사 로그
- rollback과 예상하지 못한 예외의 JSONL 기술 로그
- 읽기와 쓰기의 application 모듈 분리

다음은 제외한다.

- 정책 수집기와 외부 사이트 연동
- 퍼지 중복 탐지와 성과 기반 점수
- LLM 호출, Hook 작성, 카드 문안 생성
- Content Brief 편집 revision 생성
- Canva, Instagram Publisher, Story, Reels
- 웹 UI와 멀티프로세스 동시 writer

## 3. 전체 흐름

```text
SourceSnapshot
  └─ source_type + availability_status
          │
VerifiedFact
  ├─ target.age_min / target.age_max Number Mention
  └─ candidate_profile.application_end_date Date Mention
          │
          ▼
CandidateRun
  └─ CandidateEvaluation[]
       ├─ passed
       └─ rejected + reason codes
          │
          ▼
ListCandidateRecommendations
  └─ 마감일순 최대 5개
          │
          ▼
CandidateDecision ★
  ├─ selected
  └─ excluded + reason
          │
          ▼
ContentBrief revision 1
  └─ needs_editorial
```

모든 쓰기 Command는 상태 row와 `audit_event`를 같은 SQLite 트랜잭션에 추가한다. Query는 상태나 감사 로그를 변경하지 않는다.

## 4. 근거가 있는 후보 메타데이터

### 4.1 SourceSnapshot 확장

`SourceSnapshot`에 다음 필드를 추가한다.

```json
{
  "availability_status": "active",
  "region": "전국"
}
```

- `availability_status`: `active | withdrawn | unknown`, 기본값 `unknown`
- `region`: 선택 문자열, 기본값 `null`
- 기존 `url`은 공식 정책 상세 페이지이며 Content Brief의 출처 URL로 사용한다.
- 별도의 신청 URL은 이 단계에서 검증하지 않으며 이후 수집기 확장으로 남긴다.

후보 필터는 `active`만 통과시킨다. 기본값이 `unknown`이므로 수집기가 상태를 확인하지 않은 원문은 fail-closed 된다.

### 4.2 연령 근거

`VerifiedFact.values`에서 다음 두 필드를 후보 연령 범위로 사용한다.

```text
target.age_min
target.age_max
```

둘 다 `DirectFactValue`이고 선택된 Number Mention의 차원이 `age`여야 한다. `만 19세 이상 34세 이하`와 `만 19~34세`를 지원한다. 범위의 끝에만 `세`가 있어도 같은 범위 안의 양 끝 숫자를 `age`로 분류하는 것은 시스템 파서의 책임이다.

두 값 중 하나가 없거나, 파생값이거나, `age_min > age_max`이면 후보 평가는 `missing_age` 또는 `invalid_age_range`로 탈락한다. 기존 Verified Fact는 그대로 읽을 수 있으며 후보 메타데이터가 없는 경우에만 탈락한다.

### 4.3 신청 마감일 근거

`CandidateProfile`은 `VerifiedFact` 안에 선택적으로 포함된다.

```json
{
  "application_end_date": "2026-08-31",
  "application_end_mention_id": "ndoc_a1b2:s0004:d0001"
}
```

시스템은 persisted chunk에서 안정적인 Date Mention을 만든다. 최초 지원 형식은 다음으로 제한한다.

- `2026-08-31`
- `2026. 8. 31`
- `2026년 8월 31일`

mention ID는 `<chunk_id>:dNNNN`이다. 존재하지 않는 날짜, LLM이 만든 offset, 지원하지 않는 형식은 거부한다. `FactVerifier`는 저장된 chunk에서 mention을 다시 만들고 값과 ID가 모두 일치할 때만 profile을 Verified Fact에 포함한다.

마감일만 있고 시간이 없으므로 Asia/Seoul의 해당 날짜 `23:59:59`를 행동 가능 시간 계산에 사용한다. 이는 원문 시각을 추측하는 것이 아니라 날짜 단위 공고의 MVP 운영 규칙이다.

### 4.4 공식 출처와 활성 상태

후보 평가 시 `normalized_document → source_record`를 조회한다.

- `official`, `local_government`: 공식 출처 통과
- `news`, `other`: `unofficial_source`로 탈락
- `withdrawn`: `source_withdrawn`으로 탈락
- `unknown`: `unknown_source_status`로 탈락

`publisher`, `region`, `url`, `collected_at`은 후보 원시 속성과 Brief의 출처 표시를 위해 SourceSnapshot에서 읽는다.

## 5. 후보 하드 필터

### 5.1 Ruleset

MVP ruleset ID는 `CANDIDATE_FILTER_V1`이다. Candidate Run은 다음 설정을 불변으로 저장한다.

```json
{
  "ruleset_id": "CANDIDATE_FILTER_V1",
  "evaluated_at": "2026-08-18T10:00:00+09:00",
  "action_buffer_hours": 72,
  "recommendation_limit": 5
}
```

`evaluated_at`은 timezone-aware여야 한다. 재현 가능한 테스트와 재실행을 위해 domain service가 현재 시각을 직접 읽지 않고 Command가 값을 전달한다.

Candidate Run은 실행 시점에 DB에 저장된 모든 Verified Fact를 읽어 평가한다. Fact가 하나도 없어도 빈 run과 감사 이벤트를 정상 저장한다. 특정 Fact만 골라 실행하는 option은 만들지 않는다.

### 5.2 통과 조건

다음을 모두 만족해야 한다.

1. 연령 범위 `[age_min, age_max]`가 `[20, 39]`와 하나 이상 겹친다.
2. 출처 유형이 `official` 또는 `local_government`다.
3. 출처 상태가 `active`다.
4. 신청 마감일까지 남은 시간이 72시간 이상이다. 정확히 72시간이면 통과한다.
5. 필수 후보 메타데이터가 모두 검증돼 있다.
6. 앞의 조건 1~5를 통과한 후보 중 같은 run의 대표 exact fingerprint와 중복되지 않는다.

탈락 사유 코드는 다음으로 고정한다.

```text
missing_age
invalid_age_range
age_not_relevant
missing_deadline
deadline_too_close
unofficial_source
source_withdrawn
unknown_source_status
duplicate_exact
```

한 후보가 여러 조건에 실패하면 모든 사유를 정해진 위 순서로 저장한다. LLM 설명문은 저장하지 않는다.

### 5.3 Exact fingerprint

fingerprint 입력은 다음 정규형 JSON이다.

```json
{
  "publisher": "NFC·공백 정리된 기관명",
  "policy_name": "NFC·공백 정리된 정책명",
  "target_age_min": 19,
  "target_age_max": 34,
  "application_end_date": "2026-08-31",
  "benefit_values": {
    "benefit.amount_max": 3000000,
    "benefit.amount_per_month": 500000,
    "benefit.duration_months": 6
  }
}
```

키를 정렬한 canonical JSON UTF-8의 SHA-256을 사용한다. 같은 fingerprint가 여러 개면 다음 순서로 대표를 고른다.

1. `official`이 `local_government`보다 우선
2. `collected_at`이 최신인 Source 우선
3. `fact_id` 사전순

나머지는 `duplicate_exact`로 기록한다. 퍼지 유사도는 사용하지 않는다.

### 5.4 추천 정렬

모든 평가 결과를 저장하되 추천 Query는 통과 후보만 다음 순서로 최대 5개 반환한다.

1. `application_end_date` 오름차순
2. `collected_at` 내림차순
3. `candidate_id` 오름차순

점수와 임의 가중치는 없다.

## 6. 사람의 결정

Candidate Decision은 `selected | excluded`다.

- `selected`는 통과한 후보에만 허용한다.
- `excluded`는 통과한 추천 후보에만 허용하고 비어 있지 않은 사람의 사유가 필수다.
- 한 Candidate Run에는 `selected`가 최대 하나만 존재한다.
- 한 candidate에는 결정이 최대 하나만 존재한다.
- 결정을 수정하거나 삭제하지 않는다. 선택을 바꾸려면 새 Candidate Run을 만든다.
- `actor`는 CLI가 전달하는 비어 있지 않은 문자열이다. 초기 운영값은 `human`이다.

단일 writer라는 MVP 운영 규칙과 함께 application 검사를 수행하며, SQLite partial UNIQUE index로 run당 selected 하나를 추가 방어한다.

## 7. Content Brief v1

Brief는 `selected` 결정에 대해서만 만들 수 있다. 최초 revision은 다음 구조다.

```json
{
  "brief_id": "brief_4f20a1",
  "brief_revision_id": "brief_4f20a1:v1",
  "version": 1,
  "decision_id": "decision_90ab12",
  "fact_id": "fact_20260818_001",
  "fact_content_hash": "sha256:4a930f",
  "status": "needs_editorial",
  "audience": "만 20~34세 중 정책 조건을 만족하는 사람",
  "angle": null,
  "hook_candidates": [],
  "must_include": [
    "지원 금액과 지급 단위",
    "연령과 추가 대상 조건",
    "신청 마감일",
    "공식 출처 경로"
  ],
  "prohibited_claims": [
    "누구나 받을 수 있다는 표현",
    "조건을 생략한 최대 금액 표현",
    "지급이 확정됐다는 표현"
  ],
  "source_display": {
    "publisher": "기관명",
    "checked_at": "2026-08-18",
    "url": "https://example.go.kr/policy"
  }
}
```

- `audience`는 Verified Fact 연령과 계정 대상 20~39세의 교집합으로 만든다.
- `must_include`, `prohibited_claims`, `source_display`는 시스템이 채운다.
- `angle`과 `hook_candidates`는 이번 단계에서 비워 둔다.
- `fact_content_hash`가 Fact 바이트를 고정한다.
- 같은 결정으로 다시 생성하면 같은 canonical bytes일 때 성공으로 취급한다.
- Work/LLM 편집은 다음 단계에서 version 2 이상의 새 revision을 추가하며 v1을 수정하지 않는다.

## 8. 저장 모델과 불변성

새 테이블은 5개다.

### `candidate_run`

- `run_id` PK
- `ruleset_id`, `evaluated_at`, `action_buffer_hours`, `recommendation_limit`
- `canonical_json`, `content_hash`

### `candidate_evaluation`

- `candidate_id` PK
- `run_id` FK, `fact_id` FK
- `policy_fingerprint`, `passed`, `application_end_date`, `collected_at`
- `rejection_reasons_json`, `raw_attributes_json`
- `canonical_json`, `content_hash`
- UNIQUE `(run_id, fact_id)`
- 추천 조회용 index `(run_id, passed, application_end_date, collected_at, candidate_id)`

### `candidate_decision`

- `decision_id` PK
- `run_id` FK, `candidate_id` FK
- `decision`, `reason`, `actor`, `decided_at`
- `canonical_json`, `content_hash`
- UNIQUE `candidate_id`
- partial UNIQUE `run_id WHERE decision = 'selected'`

### `content_brief`

- `brief_revision_id` PK
- `brief_id`, `version`, `previous_revision_id`, `decision_id`, `fact_id`
- `status`, `canonical_json`, `content_hash`
- UNIQUE `(brief_id, version)`
- revision 1은 `previous_revision_id = null`

### `audit_event`

- `event_id` PK
- `command_id`, `sequence`, `event_type`, `entity_type`, `entity_id`
- `actor`, `occurred_at`, `payload_json`, `content_hash`
- UNIQUE `(command_id, sequence)`
- entity 조회 index `(entity_type, entity_id, occurred_at)`

모든 JSON은 키 정렬, NFC 문자열, UTF-8로 canonicalize한다. 같은 ID와 같은 bytes의 재시도는 성공하고, 같은 ID에 다른 bytes가 들어오면 `ImmutableRecordConflict`로 차단한다. update와 delete 경로는 만들지 않는다.

CLI는 실행 전에 UUID4 기반 `command_id`를 만들며 `--command-id`로 동일 ID를 다시 전달할 수 있다. `run_id`와 `decision_id`는 command ID에서, `candidate_id`는 `(run_id, fact_id)`에서, 최초 `brief_id`는 `decision_id`에서 결정론적으로 만든다. audit `event_id`는 `(command_id, sequence)`에서 만든다. 따라서 응답을 받지 못한 재시도도 같은 command ID를 사용하면 같은 identity로 복구된다.

## 9. 감사 로그와 기술 로그

### 9.1 DB 감사 로그

모든 상태 변경 Command는 `CommandContext`를 가진다.

```json
{
  "command_id": "cmd_6b8f31c0",
  "actor": "human|system|work",
  "occurred_at": "2026-08-18T10:00:00+09:00"
}
```

다음 이벤트를 상태 row와 같은 transaction에 append한다.

- `source.ingested`
- `fact.verified`
- `candidate.run_created`
- `candidate.evaluated`
- `candidate.selected`
- `candidate.excluded`
- `brief.created`

필터 탈락은 실패가 아니라 정상적인 `candidate.evaluated` 이벤트다. 이벤트 payload에는 원문 전체나 불필요한 개인정보를 넣지 않고 ID, reason code, hash만 넣는다.

### 9.2 JSONL 기술 로그

DB transaction이 rollback되거나 예상하지 못한 예외가 발생하면 CLI composition root가 다음 JSON 한 줄을 append한다.

```json
{
  "occurred_at": "2026-08-18T10:00:01+09:00",
  "level": "error",
  "command_id": "cmd_6b8f31c0",
  "operation": "candidate-run",
  "error_type": "IntegrityError",
  "message": "민감정보를 제거한 오류 요약"
}
```

- 기본 경로는 `.local/logs/runtime.jsonl`이고 CLI option으로 변경할 수 있다.
- `.local/`은 Git에서 제외한다.
- UTF-8 JSONL append 후 flush한다.
- 기술 로그 실패가 원래 예외를 덮어쓰지 않으며 stderr에 보조 경고만 출력한다.
- 성공한 상태 변경의 감사 원장은 DB이고 JSONL을 이중 원장으로 사용하지 않는다.

## 10. Application 경계와 CLI

쓰기 모듈은 `application/commands`, 읽기 모듈은 `application/queries`에 둔다.

```text
application/commands/run_candidates.py
application/commands/decide_candidate.py
application/commands/create_brief.py

application/queries/list_candidates.py
application/queries/get_brief.py
application/queries/list_audit_events.py
```

저장 adapter는 candidate, brief, audit별 reader/writer로 분리한다. `AuditWriter`는 기존 `IngestSourceHandler`와 `VerifyFactHandler`에도 필수 의존성으로 추가한다.

CLI 명령은 다음과 같다.

```powershell
policy-pipeline candidate-run --database .local/policy.db --actor human
policy-pipeline candidate-list --database .local/policy.db --run-id run_6b8f31c0
policy-pipeline candidate-decide --database .local/policy.db --candidate-id candidate_502a10 --decision selected --actor human
policy-pipeline candidate-decide --database .local/policy.db --candidate-id candidate_502a10 --decision excluded --reason "계정 방향과 맞지 않음" --actor human
policy-pipeline brief-create --database .local/policy.db --decision-id decision_90ab12 --actor system
policy-pipeline audit-list --database .local/policy.db --entity-id candidate_502a10
```

CLI가 command ID와 현재 시각을 생성하되 domain/service에는 값으로 전달한다. 테스트는 고정 시각과 고정 ID를 사용한다.

## 11. 오류 처리

- metadata 누락과 하드 필터 탈락: CandidateEvaluation으로 정상 저장
- 같은 ID의 다른 bytes: `ImmutableRecordConflict`
- 탈락 후보 선택: `CandidateNotPassed`
- 한 run의 두 번째 선택: `RunAlreadySelected`
- 제외 사유 누락: `ExclusionReasonRequired`
- selected가 아닌 결정로 Brief 생성: `BriefRequiresSelection`
- DB/파일/예상 밖 오류: rollback 후 JSONL 기술 로그

하나의 Command에서 상태 row와 audit event 중 하나라도 저장되지 않으면 전체 DB transaction을 rollback한다.

## 12. 테스트 완료 기준

다음 동작을 자동 테스트한다.

- 20세와 39세 경계를 포함하는 연령 교집합
- `만 19~34세` range mention의 age 차원 상속
- Date Mention 세 형식과 존재하지 않는 날짜 거부
- 정확히 72시간 통과, 72시간 미만 탈락
- `official`, `local_government`, `news`, `other` 구분
- `active`, `withdrawn`, `unknown` 구분
- 필수 metadata 누락과 잘못된 연령 범위의 reason code
- exact fingerprint 대표 선택의 결정성
- 추천 최대 5개와 마감일 정렬
- run당 selected 하나, candidate당 decision 하나
- 제외 사유 필수와 탈락 후보 선택 차단
- selected 결정만 Brief 생성 가능
- Brief의 Fact hash, source display, 시스템 필드 고정
- 상태 row와 audit event의 원자성
- DB rollback 뒤 JSONL 기술 로그 보존
- 같은 command 재시도 멱등성
- 설치된 wheel에서 새 migration과 CLI import 동작
- Query의 write 호출 금지와 production module 300줄 미만

완료 시 전체 기존 테스트와 신규 테스트가 모두 통과하고, 새 SQLite DB에서 `candidate-run → candidate-list → candidate-decide → brief-create → audit-list` 수직 흐름을 실행할 수 있어야 한다.
