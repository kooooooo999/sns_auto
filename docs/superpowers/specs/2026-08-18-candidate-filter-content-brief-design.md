# Candidate Filter와 Content Brief 설계

## 1. 목적

검증된 정책 사실 중 20~30대가 실제로 행동할 수 있는 후보를 규칙으로 좁히고, 사람이 최대 5개 중 하나를 선택한다. 선택된 후보는 별도의 Planning Harness를 거쳐 사실·출처와 기획 의도가 고정된 Content Brief가 된다.

이 단계는 조회수 예측이나 LLM 점수를 사용하지 않는다. 필터 결과, 탈락 사유, 사람의 선택, Brief 생성 결과를 SQLite에 감사 가능하게 남긴다. DB 트랜잭션 자체가 실패한 기술 오류는 별도의 JSONL 실행 로그에 남긴다.

## 2. 범위

포함 범위는 다음과 같다.

- 후보 평가에 필요한 별도 Candidate Fact Profile과 검증
- append-only Source Availability Observation
- 시스템 생성 Date Mention, 연령 Number Mention과 exact Text Span Mention
- 하드 필터, exact fingerprint 중복 제거, 최대 5개 추천
- CLI 기반 사람 선택·제외
- Planning Harness로 넘길 불변 Candidate Decision
- 성공한 Command와 정상적인 필터·결정 결과의 DB 감사 로그
- rollback과 예상하지 못한 예외의 JSONL 기술 로그
- 읽기와 쓰기의 application 모듈 분리

다음은 제외한다.

- 정책 수집기와 외부 사이트 연동
- 퍼지 중복 탐지와 성과 기반 점수
- Planning Harness 내부 동작, LLM 호출, Hook 작성, 카드 문안 생성
- Content Brief 편집 revision 생성
- Canva, Instagram Publisher, Story, Reels
- 웹 UI와 멀티프로세스 동시 writer

## 3. 전체 흐름

```text
SourceSnapshot
  └─ source_type
          │
SourceAvailabilityObservation[]
  └─ evaluated_at 이전의 최신 상태
          │
VerifiedFact
  ├─ target.age_min / target.age_max Number Mention
  └─ policy.name / application.method / 조건 Text Span Mention
          │
CandidateFactProfile
  ├─ application.end_date Date Mention
  └─ policy lineage + supersession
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
PlanningRun
  └─ 선택된 PlanningProposal
          │
          ▼
ContentBrief revision 1
  └─ needs_editorial
```

`CandidateDecision → PlanningRun → PlanningProposal → ContentBrief` 구간의 상세 계약은 [Planning Harness 설계](./2026-08-18-planning-harness-design.md)를 따른다.

모든 쓰기 Command는 상태 row와 `audit_event`를 같은 SQLite 트랜잭션에 추가한다. Query는 상태나 감사 로그를 변경하지 않는다.

## 4. 근거가 있는 후보 메타데이터

### 4.1 Source Availability Observation

기존 `SourceSnapshot`은 수집 시점의 불변 원문이므로 현재 상태를 추가하거나 갱신하지 않는다. 상태 변화는 별도의 append-only `SourceAvailabilityObservation`으로 기록한다.

```json
{
  "observation_id": "sourceobs_...",
  "source_id": "src_...",
  "status": "active",
  "observed_at": "2026-08-18T09:00:00+09:00",
  "http_status": 200,
  "observed_content_hash": "sha256:..."
}
```

- `status`: `active | withdrawn | unknown`
- `observed_at`: timezone-aware이며 미래 시각은 거부한다.
- `http_status`: 선택 값이며 상태 판정 근거로 보존한다.
- `active` observation에는 `observed_content_hash`가 필수다. `withdrawn | unknown`에서는 선택 값이다.
- `observed_content_hash`는 SourceSnapshot `content_hash`와 동일한 body bytes 및 hash 규칙으로 계산한다. 별도 정규화 규칙을 만들지 않는다.
- 같은 source에 여러 observation을 추가할 수 있지만 기존 observation을 수정하지 않는다.
- Candidate Run은 `evaluated_at` 이전 observation 중 가장 최신 값을 사용한다.
- 같은 source와 `observed_at` 조합은 하나만 허용해 동일 시각의 상충 상태를 막는다.
- observation이 없으면 `unknown_source_status`, 최신 값이 ruleset의 `source_status_max_age_hours`보다 오래됐으면 `stale_source_status`로 탈락한다.

기존 `url`은 공식 정책 상세 페이지이며 Content Brief의 출처 URL로 사용한다. 별도의 신청 URL은 이 단계에서 검증하지 않으며 이후 수집기 확장으로 남긴다.

### 4.2 연령 근거

`VerifiedFact.values`에서 다음 두 필드를 후보 연령 범위로 사용한다.

```text
target.age_min
target.age_max
```

둘 다 `DirectFactValue`이고 선택된 Number Mention의 차원이 `age`여야 한다. `만 19세 이상 34세 이하`와 `만 19~34세`를 지원한다. 범위의 끝에만 `세`가 있어도 같은 범위 안의 양 끝 숫자를 `age`로 분류하는 것은 시스템 파서의 책임이다.

두 값 중 하나가 없거나, 파생값이거나, `age_min > age_max`이면 후보 평가는 `missing_age` 또는 `invalid_age_range`로 탈락한다. 기존 Verified Fact는 그대로 읽을 수 있으며 후보 메타데이터가 없는 경우에만 탈락한다.

### 4.3 비수치 Verified Fact

Planning 입력에 필요한 정책명, 추가 대상 조건과 신청 방법을 자유 문자열로 넘기지 않는다. 기존 union에 `origin = direct_text`인 `DirectTextFactValue`를 추가한다. 새 variant를 추가해도 기존 `direct | derived` Fact의 canonical JSON은 바꾸지 않는다.

```json
{
  "origin": "direct_text",
  "value": "온라인 청년정책 포털에서 신청",
  "evidence_text_span_ids": ["ndoc_a1b2:s0008:t0001"]
}
```

초기 허용 field는 다음과 같다.

```text
policy.name
application.method
target.condition.*
benefit.condition.*
selection.condition.*
```

Draft 작성자는 persisted `chunk_id`와 exact quote를 제출한다. 시스템은 NFC와 줄바꿈만 정규화한 chunk에서 quote가 정확히 한 번 존재하는지 확인하고 offset을 계산해 `<chunk_id>:tNNNN` Text Span Mention을 만든다. LLM에게 offset을 세게 하지 않으며 quote가 없거나 여러 번 나타나면 더 긴 quote를 요구한다. 저장되는 value는 검증된 quote와 같아야 하고 paraphrase는 허용하지 않는다.

Candidate 단계는 최소 `policy.name`과 `application.method`가 있는 Fact만 통과시킨다. top-level `policy_name`은 기존 호환을 위해 유지하지만 후보 fingerprint와 Planning 입력에는 검증된 `policy.name`을 사용한다. 조건 field는 존재하는 항목을 모두 Planning 입력으로 전달한다.

### 4.4 Candidate Fact Profile과 신청 마감일 근거

기존 `VerifiedFact` 모델에 optional field를 추가하면 기존 canonical bytes와 재시도 hash가 달라진다. 따라서 후보 전용 메타데이터는 별도의 불변 `CandidateFactProfile`로 저장한다.

```json
{
  "fact_id": "fact_20260818_001",
  "policy_key": "policy_...",
  "application_end_date": "2026-08-31",
  "application_end_mention_id": "ndoc_a1b2:s0004:d0001",
  "region": "전국",
  "supersedes_fact_id": null
}
```

- 최초 profile은 `fact_id`에서 결정론적으로 `policy_key`를 만든다.
- 새 Fact가 이전 Fact를 대체하면 `supersedes_fact_id`를 지정하고 predecessor의 `policy_key`를 상속한다.
- predecessor는 같은 시점에 leaf여야 하며 한 Fact를 둘이 동시에 supersede하는 fork는 허용하지 않는다.
- Candidate Run은 다른 profile에 의해 supersede되지 않은 leaf Fact만 통과시킨다.
- Candidate Run은 `created_at <= evaluated_at`인 profile과 supersession만 사용해 해당 시점의 leaf를 결정한다.
- 기존 Verified Fact bytes와 hash는 바꾸지 않는다.

시스템은 persisted chunk에서 안정적인 Date Mention을 만든다. 최초 지원 형식은 다음이다.

- `2026-08-31`
- `2026. 8. 31.`과 공백 없는 `2026.8.31.`
- `2026년 8월 31일`

mention ID는 `<chunk_id>:dNNNN`이다. 존재하지 않는 날짜, LLM이 만든 offset, 지원하지 않는 형식은 거부한다. Profile command는 저장된 chunk에서 mention을 다시 만들고 값과 ID가 모두 일치할 때만 profile을 저장한다.

Date Mention parser가 먼저 날짜 span을 식별하고 Number Mention parser는 완전한 날짜 span을 건너뛴다. 날짜 밖의 실제 소수점과 복합 단위는 계속 fail-closed로 거절한다.

`GetSource`는 Date와 Number Mention을 분리해 제공하며, 한 chunk의 지원하지 않는 숫자 표기가 문서 전체 조회를 실패시키지 않도록 chunk별 `mention_diagnostics`를 함께 반환한다. 해당 chunk를 숫자 근거로 선택한 Fact 검증은 계속 실패하지만 다른 chunk의 Date, Text와 Number Mention은 사용할 수 있다.

마감일만 있고 시간이 없으므로 Asia/Seoul의 해당 날짜 `23:59:59`를 행동 가능 시간 계산에 사용한다. 이는 원문 시각을 추측하는 것이 아니라 날짜 단위 공고의 MVP 운영 규칙이다.

### 4.5 공식 출처와 활성 상태

후보 평가 시 `CandidateFactProfile → VerifiedFact → normalized_document → source_record`와 최신 Source Availability Observation을 조회한다.

- `official`, `local_government`: 공식 출처 통과
- `news`, `other`: `unofficial_source`로 탈락
- 최신 유효 observation이 `active`이고 `observed_content_hash`가 SourceSnapshot `content_hash`와 같음: 상태 조건 통과
- `active`지만 hash가 없거나 원문 snapshot과 다름: `source_content_unconfirmed` 또는 `source_content_changed`로 탈락
- 최신 observation이 `withdrawn`: `source_withdrawn`으로 탈락
- observation이 없거나 `unknown`: `unknown_source_status`로 탈락
- observation이 ruleset 유효기간보다 오래됨: `stale_source_status`로 탈락

`publisher`, `url`, `collected_at`은 SourceSnapshot에서, `region`은 CandidateFactProfile에서 읽는다. 최신 observation ID와 시각도 후보 원시 속성에 고정한다.

## 5. 후보 하드 필터

### 5.1 Ruleset

MVP ruleset ID는 `CANDIDATE_FILTER_V1`이다. Candidate Run은 다음 설정을 불변으로 저장한다.

```json
{
  "ruleset_id": "CANDIDATE_FILTER_V1",
  "evaluated_at": "2026-08-18T10:00:00+09:00",
  "action_buffer_hours": 72,
  "source_status_max_age_hours": 24,
  "recommendation_limit": 5
}
```

`evaluated_at`은 timezone-aware여야 한다. 재현 가능한 테스트와 재실행을 위해 domain service가 현재 시각을 직접 읽지 않고 Command가 값을 전달한다.

Candidate Run은 실행 시점에 DB에 저장된 모든 Verified Fact를 읽어 평가한다. Profile이 없거나 superseded된 Fact도 탈락 사유와 함께 평가 기록을 남긴다. Fact가 하나도 없어도 빈 run과 감사 이벤트를 정상 저장한다. 특정 Fact만 골라 실행하는 option은 만들지 않는다.

### 5.2 통과 조건

다음을 모두 만족해야 한다.

1. 연령 범위 `[age_min, age_max]`가 `[20, 39]`와 하나 이상 겹친다.
2. 출처 유형이 `official` 또는 `local_government`다.
3. 최신 출처 상태가 `active`이고 observation age가 24시간 이하이며 관측 본문 hash가 SourceSnapshot과 같다. 정확히 24시간이면 유효하다.
4. CandidateFactProfile이 존재하고 다른 Fact에 supersede되지 않은 leaf다.
5. 검증된 `policy.name`과 `application.method` text fact가 있다.
6. 신청 마감일까지 남은 시간이 72시간 이상이다. 정확히 72시간이면 통과한다.
7. 필수 후보 메타데이터가 모두 검증돼 있다.
8. 앞의 조건 1~7을 통과한 후보 중 같은 run의 대표 exact fingerprint와 중복되지 않는다.

탈락 사유 코드는 다음으로 고정한다.

```text
missing_age
invalid_age_range
age_not_relevant
missing_candidate_profile
superseded_fact
missing_text_facts
deadline_too_close
unofficial_source
source_withdrawn
unknown_source_status
stale_source_status
source_content_unconfirmed
source_content_changed
duplicate_exact
```

한 후보가 여러 조건에 실패하면 모든 사유를 정해진 위 순서로 저장한다. LLM 설명문은 저장하지 않는다.

### 5.3 Exact fingerprint

fingerprint 입력은 다음 정규형 JSON이다.

```json
{
  "publisher": "NFC·공백 정리된 기관명",
  "policy_name": "검증된 policy.name의 NFC·공백 정리 값",
  "region": "NFC·공백 정리된 지역",
  "target_age_min": 19,
  "target_age_max": 34,
  "application_end_date": "2026-08-31",
  "benefit_values": [
    {
      "field": "benefit.amount_per_month",
      "origin": "direct",
      "value": 500000
    },
    {
      "field": "benefit.duration_months",
      "origin": "direct",
      "value": 6
    },
    {
      "field": "benefit.amount_max",
      "origin": "derived",
      "value": 3000000,
      "formula_id": "MONTHLY_AMOUNT_X_MONTHS_V1",
      "inputs": [
        "benefit.amount_per_month",
        "benefit.duration_months"
      ]
    }
  ]
}
```

`benefit_values`는 Fact의 모든 `benefit.*` 값을 field 순서로 투영한다. Direct 값은 `field`, `origin`, `value`를, Derived 값은 이에 더해 `formula_id`와 선언된 input field 순서를 포함한다. 출처마다 달라지는 evidence mention ID는 fingerprint에서 제외한다.

키를 정렬한 canonical JSON UTF-8의 SHA-256을 사용한다. 같은 fingerprint가 여러 개면 다음 순서로 대표를 고른다.

1. `official`이 `local_government`보다 우선
2. `collected_at`이 최신인 Source 우선
3. `fact_id` 사전순

나머지는 `duplicate_exact`로 기록한다. 퍼지 유사도는 사용하지 않는다.

### 5.4 추천 정렬

모든 평가 결과를 저장하고 통과 후보를 다음 순서로 정렬해 최대 5개에 `recommendation_rank` 1~5를 부여한다.

1. `application_end_date` 오름차순
2. `collected_at` 내림차순
3. `candidate_id` 오름차순

나머지 통과 후보는 `recommendation_rank = null`이다. 추천 Query는 rank가 있는 후보만 반환한다. 점수와 임의 가중치는 없다.

## 6. 사람의 결정

Candidate Decision은 `selected | excluded`다.

- `selected`와 `excluded`는 모두 `recommendation_rank`가 1~5인 후보에만 허용한다.
- `excluded`에는 비어 있지 않은 사람의 사유가 필수다.
- 한 Candidate Run에는 `selected`가 최대 하나만 존재한다.
- 한 candidate에는 결정이 최대 하나만 존재한다.
- 결정을 수정하거나 삭제하지 않는다. 선택을 바꾸려면 새 Candidate Run을 만든다.
- `actor`는 CLI가 전달하는 비어 있지 않은 문자열이다. 초기 운영값은 `human`이다.

단일 writer라는 MVP 운영 규칙과 함께 application 검사를 수행하며, SQLite partial UNIQUE index로 run당 selected 하나를 추가 방어한다.

## 7. Planning Harness 인계 계약

Planning Run은 `selected` Candidate Decision에서만 만들 수 있다. 인계 시 다음 값을 고정한다.

- `decision_id`, `candidate_id`, `fact_id`, `fact_content_hash`
- `candidate_profile_content_hash`, `source_observation_id`, observation content hash
- Verified Fact 연령과 계정 대상 20~39세의 교집합
- 지원 금액과 지급 단위, 추가 대상 조건, 신청 마감일
- 공식 publisher, 확인 시각, source URL
- 다음 구조의 정책별 `policy_constraints`

```json
[
  {
    "constraint_id": "policy.derived_amount_requires_breakdown",
    "description": "파생 총액은 구성 요소와 함께 표시한다",
    "fact_refs": [
      {"fact_id": "fact_...", "field": "benefit.amount_max"},
      {"fact_id": "fact_...", "field": "benefit.amount_per_month"},
      {"fact_id": "fact_...", "field": "benefit.duration_months"}
    ]
  },
  {
    "constraint_id": "policy.no_payment_guarantee",
    "description": "선발·심사 전 지급이 확정됐다고 표현하지 않는다",
    "fact_refs": []
  }
]
```

공통 계정 금지 방향은 Planning package의 `account_profile.json`이 담당하고, 이 목록은 해당 정책에서 조건을 생략하면 의미가 바뀌는 주장만 담당한다.

Candidate 단계는 angle, hook 또는 slide 구조를 만들지 않는다. Planning Harness가 1~3개의 기획안을 만들고 사람이 하나를 선택한 뒤에만 Content Brief revision 1을 만든다. 같은 Candidate Decision에서 재작업할 때는 기존 결정을 수정하지 않고 새로운 Planning Run을 만든다.

## 8. 저장 모델과 불변성

Candidate 단계의 새 테이블은 6개다. Planning Harness와 Content Brief 테이블은 별도 설계에서 정의한다.

### `source_availability_observation`

- `observation_id` PK, `source_id` FK
- `status`, `observed_at`, `http_status`, `observed_content_hash`
- `canonical_json`, `content_hash`
- UNIQUE `(source_id, observed_at)`
- 최신 관측 조회 index `(source_id, observed_at, observation_id)`

### `candidate_fact_profile`

- `fact_id` PK/FK `verified_fact.fact_id`, `policy_key`
- `application_end_date`, `application_end_mention_id`, `region`
- `supersedes_fact_id` nullable FK `candidate_fact_profile.fact_id`, `created_at`
- `canonical_json`, `content_hash`
- partial UNIQUE `supersedes_fact_id WHERE supersedes_fact_id IS NOT NULL`
- policy leaf 조회 index `(policy_key, created_at, fact_id)`

### `candidate_run`

- `run_id` PK
- `ruleset_id`, `evaluated_at`, `action_buffer_hours`, `source_status_max_age_hours`, `recommendation_limit`
- `canonical_json`, `content_hash`

### `candidate_evaluation`

- `candidate_id` PK
- `run_id` FK, `fact_id` FK
- `policy_fingerprint`, `passed`, `recommendation_rank`, `application_end_date`, `collected_at`
- `profile_content_hash`, `source_observation_id`
- `rejection_reasons_json`, `raw_attributes_json`
- `canonical_json`, `content_hash`
- UNIQUE `(run_id, fact_id)`
- partial UNIQUE `(run_id, recommendation_rank) WHERE recommendation_rank IS NOT NULL`
- 추천 조회용 index `(run_id, passed, application_end_date, collected_at, candidate_id)`

### `candidate_decision`

- `decision_id` PK
- `run_id` FK, `candidate_id` FK
- `decision`, `reason`, `actor`, `decided_at`
- `canonical_json`, `content_hash`
- UNIQUE `candidate_id`
- partial UNIQUE `run_id WHERE decision = 'selected'`

### `audit_event`

- `event_id` PK
- `command_id`, `sequence`, `event_type`, `entity_type`, `entity_id`
- `actor`, `occurred_at`, `payload_json`, `content_hash`
- UNIQUE `(command_id, sequence)`
- entity 조회 index `(entity_type, entity_id, occurred_at)`

모든 JSON은 키 정렬, NFC 문자열, UTF-8로 canonicalize한다. 같은 ID와 같은 bytes의 재시도는 성공하고, 같은 ID에 다른 bytes가 들어오면 `ImmutableRecordConflict`로 차단한다. update와 delete 경로는 만들지 않는다.

CLI는 실행 전에 UUID4 기반 `command_id`를 만들며 `--command-id`로 동일 ID를 다시 전달할 수 있다. `run_id`와 `decision_id`는 command ID에서, `candidate_id`는 `(run_id, fact_id)`에서 결정론적으로 만든다. audit `event_id`는 `(command_id, sequence)`에서 만든다. 따라서 응답을 받지 못한 재시도도 같은 command ID를 사용하면 같은 identity로 복구된다.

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
- `source.availability_observed`
- `source.availability_rejected`
- `fact.verified`
- `candidate.profile_created`
- `candidate.profile_rejected`
- `candidate.run_created`
- `candidate.evaluated`
- `candidate.selected`
- `candidate.excluded`
- `candidate.decision_rejected`

필터 탈락은 실패가 아니라 정상적인 `candidate.evaluated` 이벤트다. 이벤트 payload에는 원문 전체나 불필요한 개인정보를 넣지 않고 ID, reason code, hash만 넣는다.

잘못된 관측 시각·Date Mention·supersession 또는 탈락·비추천 후보 선택처럼 예상 가능한 command 거절은 상태를 쓰지 않지만 operation별 `*.rejected` 이벤트를 남긴다. 주 command transaction을 rollback한 뒤 별도의 짧은 DB transaction에 command ID, actor, 대상 ID와 reason code를 기록한다. 이 감사 기록도 실패하면 원래 오류와 감사 실패를 JSONL에 함께 남긴다.

같은 command ID와 같은 입력으로 거절 명령을 재시도하면 저장된 reason code를 다시 반환하고 audit event를 중복 추가하지 않는다. 같은 command ID에 다른 입력은 `ImmutableRecordConflict`다.

### 9.2 JSONL 기술 로그

DB transaction이 기술적 이유로 rollback되거나 예상하지 못한 예외가 발생하면 CLI composition root가 다음 JSON 한 줄을 append한다. 예상 가능한 domain 거절은 앞 절의 별도 DB audit 경로를 사용한다.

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

- 기본 경로는 `%LOCALAPPDATA%\PolicyPipeline\logs\runtime.jsonl`이고 CLI option으로 변경할 수 있다.
- 사용자 단위 설정과 경로 우선순위는 Planning Harness 설계 4절을 공통 규칙으로 사용한다.
- UTF-8 JSONL append 후 flush한다.
- 기술 로그 실패가 원래 예외를 덮어쓰지 않으며 stderr에 보조 경고만 출력한다.
- 성공한 상태 변경의 감사 원장은 DB이고 JSONL을 이중 원장으로 사용하지 않는다.

## 10. Application 경계와 CLI

쓰기 모듈은 `application/commands`, 읽기 모듈은 `application/queries`에 둔다.

```text
application/commands/run_candidates.py
application/commands/decide_candidate.py
application/commands/record_source_availability.py
application/commands/create_candidate_profile.py

application/queries/list_candidates.py
application/queries/get_source_availability.py
application/queries/get_candidate_profile.py
application/queries/list_audit_events.py
```

저장 adapter는 source availability, candidate profile, candidate, audit별 reader/writer로 분리한다. `AuditWriter`는 기존 `IngestSourceHandler`와 `VerifyFactHandler`에도 필수 의존성으로 추가한다.

CLI 명령은 다음과 같다.

```powershell
policy-pipeline source-observe --source-id src_... --status active --observed-content-hash sha256:... --actor human
policy-pipeline candidate-profile-create --fact-id fact_... --application-end-mention-id ndoc_...:d0001 --region "전국" --actor human
policy-pipeline candidate-profile-create --fact-id fact_new --application-end-mention-id ndoc_...:d0002 --supersedes-fact-id fact_old --actor human
policy-pipeline candidate-run --actor human
policy-pipeline candidate-list --run-id run_6b8f31c0
policy-pipeline candidate-decide --candidate-id candidate_502a10 --decision selected --actor human
policy-pipeline candidate-decide --candidate-id candidate_502a10 --decision excluded --reason "계정 방향과 맞지 않음" --actor human
policy-pipeline audit-list --entity-id candidate_502a10
```

CLI가 command ID와 현재 시각을 생성하되 domain/service에는 값으로 전달한다. 테스트는 고정 시각과 고정 ID를 사용한다.

## 11. 오류 처리

- metadata 누락과 하드 필터 탈락: CandidateEvaluation으로 정상 저장
- 같은 ID의 다른 bytes: `ImmutableRecordConflict`
- 없거나 여러 번 나타나는 text quote: `DirectTextEvidenceMismatch`
- 미래 또는 timezone 없는 관측 시각: `InvalidObservationTime`
- active 관측의 본문 hash 누락: `ActiveObservationRequiresContentHash`
- 존재하지 않거나 잘못된 Date Mention: `InvalidApplicationEndMention`
- 이미 supersede된 predecessor 재사용: `FactSupersessionConflict`
- 탈락 또는 비추천 후보 선택: `CandidateNotRecommended`
- 한 run의 두 번째 선택: `RunAlreadySelected`
- 제외 사유 누락: `ExclusionReasonRequired`
- selected가 아닌 결정으로 Planning Run 생성: `PlanningRequiresSelectedCandidate`
- DB/파일/예상 밖 오류: rollback 후 JSONL 기술 로그

하나의 Command에서 상태 row와 audit event 중 하나라도 저장되지 않으면 전체 DB transaction을 rollback한다.

## 12. 테스트 완료 기준

다음 동작을 자동 테스트한다.

- 20세와 39세 경계를 포함하는 연령 교집합
- `만 19~34세` range mention의 age 차원 상속
- exact text quote의 시스템 offset 계산, 유일성 검사와 기존 Fact bytes 회귀
- `policy.name`, `application.method` 필수와 조건 text fact 전달
- Date Mention의 하이픈·점 구분·한글 형식과 존재하지 않는 날짜 거부
- 완전한 점 구분 날짜 span은 Number Mention에서 제외하고 다른 소수점은 계속 거부
- 지원하지 않는 숫자 chunk의 진단과 다른 chunk mention 조회 지속
- 기존 VerifiedFact bytes와 hash를 바꾸지 않는 CandidateFactProfile 저장
- Fact supersession leaf 선택과 fork 차단
- 정확히 72시간 통과, 72시간 미만 탈락
- Source Availability Observation의 append-only 이력과 `evaluated_at` 기준 최신값 선택
- 정확히 24시간 관측 통과, 초과 관측과 미래 관측 거부
- `official`, `local_government`, `news`, `other` 구분
- `active`, `withdrawn`, `unknown` 구분
- active 관측 본문 hash의 snapshot 일치·누락·변경 구분
- 필수 metadata 누락과 잘못된 연령 범위의 reason code
- benefit fingerprint의 direct/derived 의미 projection
- exact fingerprint 대표 선택의 결정성
- 추천 최대 5개, 저장된 recommendation rank와 마감일 정렬
- run당 selected 하나, candidate당 decision 하나
- selected/excluded의 추천 집합 대칭성과 제외 사유 필수
- 예상 가능한 source/profile/decision 명령 거절의 DB audit 및 실패 시 JSONL fallback
- selected 결정만 Planning Run으로 인계 가능
- 인계 데이터의 Fact hash, source display, 금지 주장 고정
- 상태 row와 audit event의 원자성
- 기술 DB rollback 뒤 JSONL 로그 보존
- 같은 command 재시도 멱등성
- 설치된 wheel에서 새 migration과 CLI import 동작
- Query의 write 호출 금지와 production module 300줄 미만

완료 시 전체 기존 테스트와 신규 테스트가 모두 통과하고, 새 SQLite DB에서 `source-observe → candidate-profile-create → candidate-run → candidate-list → candidate-decide → planning-create → audit-list` 수직 흐름을 실행할 수 있어야 한다. 이후 흐름은 Planning Harness 설계의 완료 기준을 따른다.
