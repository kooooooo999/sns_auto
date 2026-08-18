# Planning Harness 설계

## 1. 목적

사람이 선택한 정책 후보를 곧바로 카드뉴스 문안으로 만들지 않고, 먼저 1~3개의 구조화된 기획안을 만든다. 각 기획안은 저장, 공유, 의미 있는 댓글, 팔로우 중 하나를 주목표로 삼으며 검증된 사실만 참조한다. 사람은 기획안을 검토해 하나를 선택하거나 피드백과 함께 재작업을 요청한다.

초기 버전은 외부 LLM API를 직접 호출하지 않는다. 파이프라인이 파일 패키지를 내보내면 같은 컴퓨터의 Work 또는 Cowork가 결과 JSON을 작성하고, 파이프라인이 이를 다시 가져와 검증한다. DB는 상태와 감사 이력의 원본이며 파일은 교환 수단이다.

## 2. 범위

포함 범위는 다음과 같다.

- 선택된 `CandidateDecision`에서 Planning Run 생성
- 입력, 프롬프트, JSON Schema, 기준 파일을 고정한 작업 패키지 export
- Work/Cowork가 작성한 JSON import와 구조·사실·무결성 검증
- 서로 다른 주목표를 가진 기획안 1~3개 저장
- 목표별 게시 전 품질 기준과 사람의 평가
- 기획안 선택, 품질 기준 예외 승인, 피드백 기반 재작업
- 선택된 기획안에서 `ContentBrief` revision 1 생성
- 성공·정상 거절·사람 결정을 DB 감사 로그에 저장
- rollback·예상하지 못한 오류를 JSONL 기술 로그에 저장
- Windows 사용자 단위 설정과 작업 디렉터리

제외 범위는 다음과 같다.

- OpenAI 또는 다른 LLM 제공자 직접 호출
- 카드별 최종 카피, Caption, Hashtag 생성
- Canva 조작, 이미지·릴스 렌더링, Instagram 게시
- 게시 성과 수집과 자동 가중치 조정
- 여러 프로세스의 동시 writer 실행

## 3. 전체 흐름

```text
CandidateDecision(selected)
  └─ PlanningRun
       ├─ package export
       │    ├─ input.json
       │    ├─ planning_prompt.md
       │    ├─ proposal.schema.json
       │    ├─ account_profile.json
       │    ├─ goal_rubric.json
       │    ├─ resource_lock.json
       │    └─ manifest.json
       ├─ Work/Cowork가 proposal.draft.json 작성
       ├─ import 및 검증
       │    ├─ 실패: validation_report.json
       │    └─ 성공: PlanningProposal 1~3개
       ├─ 사람 검토
       │    ├─ selected
       │    └─ rework_requested
       │         └─ parent_run_id를 가진 새 PlanningRun
       └─ selected PlanningProposal
            └─ ContentBrief revision 1
```

`ContentBrief`는 더 이상 `CandidateDecision`에서 직접 생성하지 않는다. 반드시 선택된 `PlanningProposal`을 거친다.

## 4. 환경과 설정

### 4.1 사용자 단위 런타임 디렉터리

한 컴퓨터의 모든 Git worktree가 같은 운영 데이터를 사용하도록 기본 루트는 다음과 같다.

```text
%LOCALAPPDATA%\PolicyPipeline\
├─ config.env
├─ data\policy.db
├─ planning\<planning_run_id>\
├─ logs\runtime.jsonl
└─ exports\
```

저장소에는 `.env.example`만 커밋한다. `config.env`, DB, 실행 로그, 교환 파일은 저장소 밖에 있으므로 Git에 들어가지 않는다.

### 4.2 설정 우선순위

설정은 `pydantic-settings`로 읽고 다음 우선순위를 사용한다.

1. CLI option
2. 프로세스 환경 변수
3. `--env-file`로 지정한 파일
4. `%LOCALAPPDATA%\PolicyPipeline\config.env`
5. 코드 기본값

설정 객체를 만드는 composition root만 환경을 읽는다. domain과 application 계층에는 해석이 끝난 경로와 값만 전달한다. 필요한 디렉터리는 CLI 시작 시 생성한다.

### 4.3 비밀값

`config.env`에는 DB 경로, 로그 경로, 작업 루트, 기본 actor처럼 비밀이 아닌 값만 둔다. 향후 Meta, OpenAI, 이미지 호스팅 자격 증명은 `SecretProvider` 인터페이스 뒤에서 Windows Credential Manager로 읽는다. 이번 단계에서는 비밀값 provider를 구현하지 않는다.

## 5. 버전 관리되는 저장소 리소스

다음 파일을 저장소에 커밋한다.

```text
resources/planning/account_profile_v1.json
resources/planning/planning_prompt_v1.md
resources/planning/proposal_v1.schema.json
resources/planning/goal_rubric_v1.json
resources/planning/resources.lock.json
resources/analytics/performance_metrics_v1.json
```

- `account_profile_v1.json`: 계정의 독자, 다루는 범위, 말투, 금지 방향
- `planning_prompt_v1.md`: 입력과 출력 계약, 기획 작업 지시
- `proposal_v1.schema.json`: `proposal.draft.json` 구조
- `goal_rubric_v1.json`: 게시 전 목표 적합성 기준
- `resources.lock.json`: planning 리소스의 경로, version, SHA-256 잠금
- `performance_metrics_v1.json`: 게시 후 지표 공식과 콜드스타트 기준

Planning package는 account profile, prompt, schema, rubric과 resource lock snapshot을 고정한다. 성과 지표 정의는 기획 생성 입력이 아니므로 package hash에 포함하지 않는다.

리소스 내용을 바꾸면 기존 파일을 수정하지 않고 v2를 추가한다. 각 Planning Run은 자신이 사용한 version과 SHA-256을 저장하며 실제 bytes도 package artifact로 보존한다. 따라서 과거 실행 재현은 현재 저장소의 같은 이름 파일이 아니라 run artifact를 기준으로 한다.

테스트는 `resources.lock.json`의 모든 경로와 실제 SHA-256이 일치하고, version이 붙은 planning 리소스가 lock에 빠지지 않았는지 검사한다. Lock은 고의 변경을 기술적으로 금지하는 보안 장치가 아니라 기존 version의 우발적 덮어쓰기를 변경 시점에 드러내는 장치다.

## 6. Planning Run과 파일 계약

### 6.1 상태

Planning Run 상태는 다음 중 하나다.

```text
created
package_exported
draft_received
validation_rejected
awaiting_review
selected
rework_requested
```

허용 전이만 application command에서 수행하며 과거 상태로 되돌리지 않는다.

`planning_run.status`는 실행을 위한 유일한 mutable projection이다. 입력과 resource가 이미 정해져 있으므로 `planning-create`가 파일을 쓰기 전에 `expected_package_hash`까지 계산해 immutable run snapshot에 넣는다. 상태를 바꿀 때는 현재 상태를 조건으로 검사하고 같은 DB transaction에 대응하는 `audit_event`를 append한다. 입력 snapshot, expected hash, artifact, proposal, decision과 Content Brief는 수정하지 않는다. 따라서 현재 상태는 빠르게 조회하면서도 전체 상태 이력은 audit event로 재구성할 수 있다.

### 6.2 작업 디렉터리

```text
%LOCALAPPDATA%\PolicyPipeline\planning\<run_id>\
├─ input.json
├─ planning_prompt.md
├─ proposal.schema.json
├─ account_profile.json
├─ goal_rubric.json
├─ resource_lock.json
├─ manifest.json
├─ proposal.draft.json
├─ validation_report.json
└─ accepted\
   ├─ draft_<raw_sha256>.json
   └─ proposal_<canonical_sha256>.json
```

`proposal.draft.json`만 외부 작업자가 작성한다. 나머지 export 파일은 파이프라인 소유다. `validation_report.json`은 import가 실패하거나 사람의 재작업 요청이 있을 때 파이프라인이 작성한다.

### 6.3 `input.json`

`input.json`에는 다음만 포함한다.

- `planning_run_id`, `candidate_decision_id`, `fact_id`, `fact_content_hash`
- `candidate_profile_content_hash`, `source_observation_id`, `source_observation_content_hash`
- 검증된 정책명, 대상, 혜택, 기간, 신청 방법, 공식 출처
- 각 값이 참조할 수 있는 `{fact_id, field}` 구조의 안정적인 `fact_ref`
- Candidate 단계가 고정한 정책별 `policy_constraints`
- 계정 프로필 ID와 기획 기준 버전
- 목표별로 파이프라인이 미리 계산한 `allowed_proposal_ids`
- 이전 run이 있으면 `root_run_id`, `parent_run_id`와 모든 조상의 누적 피드백

원문 전체나 검증되지 않은 후보 값은 넣지 않는다. Work/Cowork가 새 사실을 추론할 수 있는 여지를 줄이고 필요한 사실만 전달한다.

참조 가능한 값은 다음 의미의 `facts` 배열로 제공한다.

```json
{
  "fact_ref": {"fact_id": "fact_...", "field": "benefit.duration_months"},
  "value_type": "integer",
  "value": 6,
  "origin": "direct",
  "record_source": "verified_fact",
  "qualifiers": ["maximum"]
}
```

Date와 CandidateFactProfile 값도 같은 Fact ID 아래 field로 노출하지만 각 항목의 `record_source`에 `verified_fact | candidate_fact_profile`을 표시한다. Importer는 이 배열만 binding resolver의 입력으로 사용한다.

### 6.4 manifest와 package hash

각 export 파일은 exact bytes로 SHA-256을 계산한다. JSON 파일은 key 정렬, NFC 문자열, 공백 없는 UTF-8 canonical JSON로 먼저 직렬화한다. Markdown은 저장된 UTF-8 bytes를 그대로 사용한다.

`manifest.json`의 `package_material`은 다음 이름을 고정해서 가진다.

```json
{
  "planning_run_id": "planrun_...",
  "input_sha256": "...",
  "prompt_sha256": "...",
  "schema_sha256": "...",
  "account_profile_sha256": "...",
  "goal_rubric_sha256": "...",
  "resource_lock_sha256": "..."
}
```

`package_hash`는 `package_material`의 canonical JSON UTF-8 bytes에 대한 SHA-256이다. `manifest.json`은 `package_material`과 `package_hash`를 함께 저장한다. 파일명 순서나 문자열 이어붙이기에 의존하지 않는다.

`proposal.draft.json`은 `planning_run_id`와 `package_hash`를 그대로 되돌려줘야 한다. Import는 manifest와 모든 구성 파일의 해시를 다시 계산한 뒤 draft를 읽는다.

`account_profile.json`, `goal_rubric.json`, `resource_lock.json`은 선택된 저장소 리소스의 exact bytes를 package에 복사한 것이다. 따라서 Work/Cowork가 저장소의 다른 경로를 추측하지 않아도 package만으로 작업할 수 있다.

Export 시 현재 저장소 리소스가 run에 고정된 hash와 다르거나 없으면 run의 기대값을 갱신하지 않고 `PlanningResourceVersionUnavailable`로 중단한다. 운영자는 Git에서 해당 version 파일을 복원하거나 새 resource version을 사용하는 새 Planning Run을 만든다.

### 6.5 import 원본 보존

Import는 draft의 raw bytes를 먼저 읽어 해시를 계산하고, 같은 파일시스템의 임시 파일을 거쳐 `accepted/draft_<sha256>.json`으로 원자적으로 복사한다. 파싱과 검증에 성공한 각 proposal은 canonical JSON bytes로 `accepted/proposal_<sha256>.json`에 별도 저장한다.

Draft는 최대 1 MiB까지만 읽는다. 크기를 넘으면 원본을 accepted 경로에 복사하지 않고 `PlanningDraftTooLarge`로 거절한다.

DB에는 artifact 종류, 상대 경로, SHA-256, byte size를 저장한다. 같은 run의 같은 `artifact_type`에 같은 bytes를 다시 제출하면 성공으로 취급하고, 다른 bytes면 `ImmutableRecordConflict`로 차단한다.

### 6.6 파일과 DB의 실패 복구

파일시스템과 SQLite를 하나의 transaction으로 묶을 수 없으므로 파이프라인은 Candidate Decision snapshot과 run에 잠긴 resource hash에서 기대 package를 먼저 staging 디렉터리에 완성한다. 이후 최종 디렉터리로 원자적으로 rename하고 DB 상태와 audit event를 commit한다.

DB commit 전에 실패해 artifact row 없이 최종 파일만 남으면 다음 재시도가 기대 package를 다시 계산한다.

- 모든 파일 hash가 기대값과 같으면 기존 파일을 artifact로 채택한다.
- 하나라도 다르면 기존 run 디렉터리를 삭제하지 않고 `%LOCALAPPDATA%\PolicyPipeline\planning\quarantine\<run_id>_<timestamp>_<directory_hash>\`로 이동한다.
- staging에서 새 package를 설치하고 DB에 등록한다.

사용자가 이미 만든 `proposal.draft.json`도 quarantine에 보존한다. 채택·격리 결과와 경로는 JSONL에 남기며 별도의 파괴적인 reset 명령은 만들지 않는다.

`directory_hash`는 디렉터리 안의 모든 regular file을 상대 경로순으로 정렬한 `{relative_path, sha256}` 배열의 canonical JSON hash다. quarantine 디렉터리 자체는 계산 대상이 아니다.

## 7. Planning Proposal 계약

Draft는 1~3개의 proposal을 가진다. 강제로 세 개를 만들 필요는 없으며 정책 특성상 적합한 목표가 하나뿐이면 하나만 제출할 수 있다.

정책 숫자와 날짜는 자유 산문으로 받지 않는다. Proposal의 hook, slide message와 CTA는 `template`과 `bindings`로 구성한다. 각 binding은 정확한 field에 결속되며 표시 문자열은 파이프라인이 만든다.

각 proposal의 최소 구조는 다음과 같다.

```json
{
  "proposal_id": "proposal_...",
  "primary_goal": "save",
  "audience_problem": "신청 조건을 한 번에 확인하기 어렵다",
  "editorial_hypothesis": "조건과 순서를 정리하면 저장할 이유가 생긴다",
  "angle": "신청 전 핵심 체크리스트",
  "angle_type": "checklist",
  "hook": {
    "template": "신청 전에 {deadline}와 {duration}을 확인하세요",
    "bindings": [
      {
        "slot": "deadline",
        "fact_ref": {
          "fact_id": "fact_20260818_001",
          "field": "application.end_date"
        },
        "display_style": "korean_date"
      },
      {
        "slot": "duration",
        "fact_ref": {
          "fact_id": "fact_20260818_001",
          "field": "benefit.duration_months"
        },
        "display_style": "months_ko"
      }
    ]
  },
  "hook_type": "actionable_checklist",
  "goal_fit": [
    {
      "criterion_id": "save.reusable_value",
      "evidence_refs": ["slide:2", "slide:6"],
      "explanation": "대상 조건과 신청 순서를 다시 찾을 수 있게 구성한다"
    },
    {
      "criterion_id": "save.action_structure",
      "evidence_refs": ["slide:2", "slide:5", "slide:6"],
      "explanation": "대상부터 신청과 마감까지 행동 순서로 배열한다"
    },
    {
      "criterion_id": "save.cta_alignment",
      "evidence_refs": ["cta"],
      "explanation": "신청 시 다시 확인하는 용도와 저장 행동을 연결한다"
    }
  ],
  "slides": [
    {
      "position": 1,
      "purpose": "hook",
      "message": {
        "template": "신청 전에 확인할 조건을 정리합니다",
        "bindings": []
      }
    },
    {
      "position": 2,
      "purpose": "eligibility",
      "message": {
        "template": "대상 연령은 {age_min}부터 {age_max}까지입니다",
        "bindings": [
          {
            "slot": "age_min",
            "fact_ref": {"fact_id": "fact_20260818_001", "field": "target.age_min"},
            "display_style": "age_ko"
          },
          {
            "slot": "age_max",
            "fact_ref": {"fact_id": "fact_20260818_001", "field": "target.age_max"},
            "display_style": "age_ko"
          }
        ]
      }
    },
    {
      "position": 3,
      "purpose": "benefit",
      "message": {
        "template": "지원 규모는 {benefit_breakdown}입니다",
        "bindings": [
          {
            "slot": "benefit_breakdown",
            "fact_ref": {"fact_id": "fact_20260818_001", "field": "benefit.amount_max"},
            "display_style": "derived_amount_breakdown_ko"
          }
        ]
      }
    },
    {
      "position": 4,
      "purpose": "conditions",
      "message": {
        "template": "추가 조건은 {condition}입니다",
        "bindings": [
          {
            "slot": "condition",
            "fact_ref": {"fact_id": "fact_20260818_001", "field": "target.condition.001"},
            "display_style": "text_exact"
          }
        ]
      }
    },
    {
      "position": 5,
      "purpose": "application",
      "message": {
        "template": "신청은 {application_method} 방식으로 진행합니다",
        "bindings": [
          {
            "slot": "application_method",
            "fact_ref": {"fact_id": "fact_20260818_001", "field": "application.method"},
            "display_style": "text_exact"
          }
        ]
      }
    },
    {
      "position": 6,
      "purpose": "deadline",
      "message": {
        "template": "마감일은 {deadline}입니다",
        "bindings": [
          {
            "slot": "deadline",
            "fact_ref": {"fact_id": "fact_20260818_001", "field": "application.end_date"},
            "display_style": "korean_date"
          }
        ]
      }
    },
    {
      "position": 7,
      "purpose": "summary",
      "message": {
        "template": "신청 전에 대상과 마감 조건을 다시 확인하세요",
        "bindings": []
      }
    }
  ],
  "cta": {
    "type": "save",
    "message": {
      "template": "신청할 때 다시 보도록 저장해 두세요",
      "bindings": []
    }
  },
  "risk_notes": []
}
```

규칙은 다음과 같다.

- `primary_goal`: `save | share | meaningful_comment | follow`
- 같은 run 안에서 `primary_goal`은 중복할 수 없다.
- `slides`는 정확히 7개이며 position은 1부터 7까지 중복 없이 존재한다.
- `fact_ref`는 `{fact_id, field}` 객체이며 `input.json`에 있는 정확한 field만 참조한다. 문자열 별칭은 허용하지 않는다.
- template의 모든 `{slot}`은 같은 객체의 binding 하나와 정확히 대응하며 사용되지 않은 binding도 허용하지 않는다.
- template에는 아라비아 숫자, 소수, 금액·기간·날짜 표기를 직접 쓸 수 없다. 구조의 `position` 같은 시스템 숫자는 이 제한의 대상이 아니다.
- binding의 `display_style`은 field type에 맞는 allowlist 값이어야 한다. 최초 값은 `text_exact`, `korean_date`, `currency_full_ko`, `currency_short_ko`, `months_ko`, `age_ko`, `integer_ko`, `derived_amount_breakdown_ko`다.
- 파이프라인은 원본 integer/date에서 표시 문자열과 사람 검토용 preview를 결정론적으로 만든다. 표시 문자열을 다시 파싱해 검증하지 않는다.
- 정책명, 신청 방법과 비수치 조건도 가능하면 `direct_text` field의 `text_exact` binding으로 넣는다. 자유 문장의 의미상 사실 일치는 공통 사실 안전 rubric에서 최종 확인한다.
- angle, audience problem, hypothesis, goal-fit explanation과 risk note를 포함한 다른 자유 텍스트에도 숫자 glyph나 날짜 표기를 직접 넣지 않는다. 정책 수치는 BoundText binding에서만 표현한다.
- 새로운 대상, 혜택, 마감, 신청 방법을 추가할 수 없다.
- 파생 금액 field는 단독 binding할 수 없다. `derived_amount_breakdown_ko` style로만 사용하며 formatter가 검증된 구성 요소와 총액을 함께 표시한다.
- `goal_fit`은 해당 목표의 필수 criterion ID를 모두 다루며, 자기 채점 점수는 제출하지 않는다.
- `proposal_id`는 `proposal_<SHA256(run_id + "|" + primary_goal)의 앞 24자리>`이며 `input.json.allowed_proposal_ids`에서 제공한다. Work/Cowork는 계산하지 않고 해당 ID를 그대로 사용한다.
- proposal list는 `save`, `share`, `meaningful_comment`, `follow` 순서로 canonicalize하므로 draft의 배열 순서가 달라도 같은 논리적 결과는 같은 bytes가 된다.

Draft에는 preview를 받지 않는다. Importer가 검증된 template과 binding을 `ResolvedPlanningProposal`로 변환하면서 hook, 각 slide와 CTA의 `rendered_preview`를 생성한다. DB의 proposal canonical JSON과 `accepted/proposal_<sha256>.json`에는 이 resolved 형태를 저장하므로 사람은 시스템이 실제로 해석한 문구를 검토한다.

## 8. 게시 전 검토 기준

### 8.1 기준의 성격

`goal_rubric_v1.json`은 임의의 100점 점수를 만들지 않는다. 모든 proposal에 적용되는 사실 안전 기준과 목표별 품질 기준을 분리하며, 사람은 각 항목을 `pass | fail`로 판정한다. 시스템은 criterion ID와 근거 참조의 완전성을 확인하고 의미상 충족 여부는 사람이 판단한다.

### 8.2 공통 사실 안전 기준

- `facts.no_unverified_claim`: 대상, 조건, 혜택, 기간, 신청 절차에 입력 사실로 뒷받침되지 않는 주장이 없다.
- `facts.qualifiers_preserved`: 최대 금액, 일부 대상, 선발·심사 조건처럼 의미를 바꾸는 한정 조건이 빠지지 않았다.

두 항목은 모든 proposal에 필수이며 사람이 `fail`로 판단하면 예외 승인할 수 없다.

### 8.3 목표별 품질 기준

`save`:

- `save.reusable_value`: 나중에 다시 볼 구체적인 정보가 있다.
- `save.action_structure`: 체크리스트, 신청 순서, 조건표, 핵심 날짜 중 하나 이상의 재사용 구조가 있다.
- `save.cta_alignment`: CTA가 실제 재사용 가치와 연결된다.

`share`:

- `share.clear_recipient`: 누구에게 공유할 정보인지 구체적이다.
- `share.reason_to_send`: 대상 조건, 마감 또는 실질 혜택처럼 지금 전달할 이유가 있다.
- `share.cta_alignment`: CTA가 해당 수신자에게 전달하는 행동과 연결된다.

`meaningful_comment`:

- `comment.answerable_question`: 독자가 구체적으로 답할 수 있는 질문이 있다.
- `comment.useful_response`: 경험, 신청 질문 또는 정책 이해에 도움이 되는 응답을 유도한다.
- `comment.no_engagement_bait`: 의미 없는 한 글자 댓글이나 무관한 태그를 요구하지 않는다.

`follow`:

- `follow.future_value`: 이후에 받을 정보의 종류가 구체적이다.
- `follow.account_scope`: 후속 가치가 계정의 정책 정보 범위와 일치한다.
- `follow.no_false_promise`: 확인되지 않은 실시간 알림이나 지속 업데이트를 보장하지 않는다.

### 8.4 선택과 예외 승인

사실, 출처, binding, schema, package hash 같은 코드 hard validation 오류와 공통 사실 안전 기준 실패는 예외 승인할 수 없다. 이런 run은 재작업해야 한다.

Hard validation을 통과했지만 목표 기준이 하나 이상 `fail`이면 사람은 다음 중 하나를 선택한다.

- 피드백과 함께 `rework_requested`
- 비어 있지 않은 예외 사유를 적고 proposal 선택

목표별 품질 기준만 예외 승인할 수 있다. 예외 선택은 실패 criterion ID, rubric version·hash, actor, 시각, 사유를 `planning.quality_override_used` 감사 이벤트에 저장한다. 기준을 통과한 정상 선택도 공통·목표 rubric 결과 전체를 decision에 저장한다.

## 9. 게시 후 성과 기준

### 9.1 정의 파일

`resources/analytics/performance_metrics_v1.json`에 다음을 고정한다.

| 목표 | 대표 지표 |
|---|---|
| 저장 | `saves / reach` |
| 공유 | `shares / reach` |
| 의미 있는 댓글 | `human_labeled_meaningful_comments / reach` |
| 팔로우 | 플랫폼이 제공하면 `attributed_follows / reach`, 아니면 명시한 대체 지표 |

분모가 0이거나 지표를 플랫폼에서 받을 수 없으면 0으로 만들지 않고 `unavailable`과 사유를 저장한다. 실제 Meta API 필드와 대체 지표는 Analytics 단계 착수 시 당시 공식 문서로 확인한다.

`human_labeled_meaningful_comments`에는 정책 질문, 신청 경험, 사실 정정 또는 다른 독자에게 도움이 되는 구체적 응답만 포함한다. 이모지만 있는 댓글, 단순 태그, 광고와 반복 댓글은 제외하며 사람의 분류 결과를 원댓글 ID와 함께 보존한다.

### 9.2 콜드스타트와 기준선

- 전체 게시물 30개 전에는 원시 숫자만 적재하고 좋음·나쁨을 판정하지 않는다.
- 전체 30개 이상이고 해당 `primary_goal` 표본이 5개 이상일 때만 목표별 기준선을 만든다.
- 도달 규모 차이를 줄이기 위해 `0~499`, `500~1,999`, `2,000 이상`의 같은 reach band 안에서 비교한다.
- 전체 30개, 해당 목표 5개뿐 아니라 해당 목표와 reach band의 유효 표본도 5개 이상이어야 한다.
- 분포의 P25 미만은 `weak`, P25 이상 P75 미만은 `baseline`, P75 이상은 `strong`으로 분류한다.
- 기준선은 기간, 목표, reach band, 표본 수, metric definition 버전, 계산식과 percentile 값을 함께 저장한다.
- 표본이나 지표가 부족하면 `insufficient_data`이며 이전 기준을 임의로 복사하지 않는다.

초기 30건으로 모든 목표·reach band가 활성화될 가능성은 낮다. 일부 bucket만 기준선이 생기고 상당 기간 나머지가 `insufficient_data`인 상태를 정상으로 본다.

이번 Planning Harness 구현에서는 정의 파일과 proposal의 분석 연결 키만 만든다. metric 수집, reach band 산정과 `performance_baseline` DB 테이블은 Analytics 단계에서 구현한다.

## 10. 검증 단계

Import는 다음 순서로 fail-closed 검증한다.

1. 동일 command 재시도가 아니면 실행 상태가 `package_exported`인지 확인
2. manifest와 package 구성 파일의 exact SHA-256 재계산
3. draft의 `planning_run_id`, `package_hash` 일치 확인
4. UTF-8 JSON 파싱과 JSON Schema 검증
5. proposal 수 1~3개, 목표 중복 금지, 7장 position 검증
6. 모든 `{fact_id, field}` ref와 `goal_fit.criterion_id` 존재 확인
7. 모든 자유 텍스트의 literal 숫자 금지와 hook, slide, CTA의 slot-binding 일대일 대응, field별 display style, 파생값 표시 규칙 검사
8. `account_profile.json`의 공통 금지 방향과 `input.json.policy_constraints`의 정책별 금지 규칙 검사
9. canonical proposal 저장과 `awaiting_review` 전이

LLM 산문에서 숫자를 추출하거나 core number parser를 재사용하지 않는다. 구조화된 binding과 금지 표현은 코드가 검사하고, 비수치 의미의 사실 일치는 공통 사실 안전 rubric에서, 흥미도와 독자 적합성은 목표 rubric에서 사람이 검토한다.

## 11. 사람 검토와 재작업

사람은 `awaiting_review` run의 proposal을 보고 criterion별 `pass | fail`과 선택 사유를 남긴다.

- `selected`: proposal 하나와 rubric 결과를 고정하고 run을 종료한다.
- `rework_requested`: 비어 있지 않은 피드백을 저장하고 run을 종료한다.

재작업은 기존 run을 다시 열지 않는다. 최초 run은 `root_run_id = run_id`, `parent_run_id = null`이다. 자식은 최초 `root_run_id`를 상속하고 `parent_run_id`로 직전 run을 가리키며, 새 `input.json`에 모든 조상 run의 피드백을 오래된 순서로 포함한다.

- `errors`: 반드시 고쳐야 하는 구조·사실·무결성 문제
- `rubric_failures`: 목표 적합성 미달 criterion
- `warnings`: 과장 가능성이나 모호성처럼 사람 확인이 필요한 문제
- `suggested_actions`: proposal의 어느 부분을 어떻게 수정할지
- `failed_fact_refs`: 문제가 된 `{fact_id, field}` 참조 객체

`validation_rejected` run은 사람이 결정 row를 만들지 않고 이 보고서를 입력으로 자식 run을 생성한다. `awaiting_review` run은 사람의 `rework_requested` 결정과 함께 같은 구조의 피드백을 남긴다. 두 경우 모두 기존 run을 수정하거나 다시 import하지 않는다.

피드백 항목은 안정적인 `issue_id`를 가지며 같은 issue는 최신 상태로 병합하되 발생 이력은 유지한다. 재작업 깊이는 제한하지 않는다. 사람이 매번 트리거하므로 자동 무한 루프는 없으며 5회차부터 CLI가 경고를 표시하고 audit payload에 깊이를 기록한다.

`validation_report.json`은 이 구조를 사용한다. 기술 예외의 stack trace나 비밀값은 넣지 않는다.

## 12. Content Brief 연결

Content Brief revision 1은 선택된 Planning Proposal에서만 생성한다. 최소한 다음을 고정한다.

- `planning_decision_id`, `planning_proposal_id`, proposal content hash
- `primary_goal`, `angle`, `angle_type`, 구조화된 hook과 `hook_type`
- 7장별 목적, template, binding과 파이프라인이 만든 preview
- CTA type, template와 binding
- Verified Fact hash와 공식 출처 표시
- 사람 rubric 결과와 품질 예외 승인 여부
- 상태 `needs_editorial`

Content Brief는 최종 카피가 아니다. 후속 Copy Generator가 Verified Fact와 Brief를 입력으로 사용하며, 기획 단계에서 승인하지 않은 새로운 정책 사실을 추가할 수 없다.

`proposal_id`, `primary_goal`, `angle_type`, `hook_type`은 향후 게시 artifact와 성과 지표까지 전달해 어떤 기획이 작동했는지 연결한다.

## 13. 저장 모델과 불변성

### `planning_run`

- `run_id` PK
- `candidate_decision_id` FK, `root_run_id` non-null self FK, `parent_run_id` nullable self FK
- `status`, `created_at`
- account profile, prompt, schema, rubric의 version과 hash
- `expected_package_hash`, `canonical_json`, `content_hash`

`canonical_json`과 `content_hash`는 status를 제외한 immutable run snapshot이다. `expected_package_hash`는 manifest의 `package_hash`와 같아야 한다.

### `planning_artifact`

- `artifact_id` PK, `run_id` FK
- `artifact_type`, `relative_path`, `sha256`, `byte_size`, `created_at`
- UNIQUE `(run_id, artifact_type)`

`artifact_type`은 run 안의 논리적 파일 ID다. Package 파일은 `input`, `prompt`, `schema`, `account_profile`, `goal_rubric`, `resource_lock`, `manifest`를 사용하고 import 산출물은 `raw_draft`, `proposal:<proposal_id>`, `validation_report`를 사용한다. 따라서 proposal이 여러 개여도 각각 run당 하나라는 불변식이 유지된다.

### `planning_proposal`

- `proposal_id` PK, `run_id` FK
- `primary_goal`, `angle_type`, `hook_type`
- `canonical_json`, `content_hash`, `created_at`
- UNIQUE `(run_id, primary_goal)`

### `planning_decision`

- `planning_decision_id` PK, `run_id` FK
- `proposal_id` nullable FK
- `decision`: `selected | rework_requested`
- `rubric_results_json`, `reason`, `override_reason`, `actor`, `decided_at`
- `canonical_json`, `content_hash`
- UNIQUE `run_id`

`selected`면 같은 run 소속 `proposal_id`가 필수다. `rework_requested`면 proposal은 선택 사항이고 피드백 reason은 필수다. 목표 품질 criterion이 fail인 selected decision에는 `override_reason`이 필수다. Hard validation 또는 공통 사실 안전 criterion이 실패한 run에는 selected decision을 만들 수 없다.

기존 `content_brief`에는 `planning_decision_id`, `planning_proposal_id`, `proposal_content_hash`를 추가하고, revision 1의 직접 원인인 candidate decision 대신 planning decision을 참조한다. Candidate와 Verified Fact 연결은 planning run을 통해 추적한다.

`planning_run.status`를 제외한 입력 snapshot, artifact, proposal, decision과 Brief row는 insert-only다. 같은 결정론적 ID와 같은 canonical bytes 재시도는 성공이고, 같은 ID와 다른 bytes는 `ImmutableRecordConflict`다.

`run_id`와 `planning_decision_id`는 command ID에서, `artifact_id`는 `(run_id, artifact_type)`에서 결정론적으로 만든다. 모든 쓰기 CLI는 `--command-id`를 받을 수 있다.

같은 command ID와 같은 입력을 재시도하면 현재 run 상태가 이미 다음 단계로 진행됐더라도 이전에 commit된 결과를 반환한다. 같은 command ID에 다른 입력은 차단한다. 처음 실행하는 command만 현재 상태가 기대 상태인지 검사한다. 예를 들어 성공한 `planning-import`의 동일 재시도는 `awaiting_review` 상태에서 proposal을 다시 쓰지 않고 기존 proposal을 반환한다.

## 14. 감사 로그와 기술 로그

다음 정상 도메인 사건은 상태 row와 같은 DB transaction에서 `audit_event`에 append한다.

- `planning.run_created`
- `planning.package_exported`
- `planning.draft_received`
- `planning.import_rejected`
- `planning.proposals_imported`
- `planning.proposal_selected`
- `planning.rework_requested`
- `planning.quality_override_used`
- `planning.command_rejected`
- `brief.created`

검증 거절은 정상적인 도메인 결과이므로 DB 감사 로그에 reason code와 관련 entity hash를 저장한다. 기술적 DB rollback, 파일 I/O 실패, 예상하지 못한 예외는 `%LOCALAPPDATA%\PolicyPipeline\logs\runtime.jsonl`에 `command_id`, operation, error type과 민감정보를 제거한 요약을 남긴다.

export 전 import, 선택되지 않은 후보로 run 생성, 사실 안전 기준 실패 proposal 선택처럼 예상 가능한 command precondition 거절은 상태 row를 만들지 않지만 `planning.command_rejected`를 별도의 짧은 DB transaction에 기록한다. 이 감사 기록도 실패하면 원래 reason code와 감사 실패를 JSONL에 함께 남긴다.

같은 command ID와 같은 입력의 거절 재시도는 기존 reason code를 반환하고 audit event를 중복 추가하지 않는다. 같은 command ID에 다른 입력은 `ImmutableRecordConflict`다.

성공 기록을 JSONL에 중복 저장하지 않고 기술 오류를 DB audit에 억지로 쓰지 않는다. DB transaction이 실패했을 때도 오류를 잃지 않도록 두 경로를 분리한다.

## 15. Application 경계와 CLI

쓰기와 읽기를 다음처럼 분리한다.

```text
application/commands/create_planning_run.py
application/commands/export_planning_package.py
application/commands/import_planning_draft.py
application/commands/decide_planning_proposal.py
application/commands/create_brief.py

application/queries/get_planning_run.py
application/queries/list_planning_proposals.py
application/queries/get_validation_report.py
application/queries/get_brief.py
```

초기 CLI 흐름은 다음과 같다.

```powershell
policy-pipeline planning-create --decision-id decision_... --actor human
policy-pipeline planning-export --run-id planrun_... --actor human
policy-pipeline planning-import --run-id planrun_... --actor work
policy-pipeline planning-list --run-id planrun_...
policy-pipeline planning-decide --run-id planrun_... --proposal-id proposal_... --decision selected --actor human
policy-pipeline planning-decide --run-id planrun_... --decision rework_requested --reason "마감 조건을 더 앞에 배치" --actor human
policy-pipeline planning-rework --run-id planrun_... --actor human
policy-pipeline brief-create --planning-decision-id plandecision_... --actor system
```

`planning-rework`는 `validation_rejected`의 보고서 또는 `rework_requested`의 피드백을 읽어 새 child run을 만든다.

현재는 사람이 트리거한 순차 실행만 지원하고 동시 실행을 금지한다. 별도 작업 잠금은 만들지 않는다.

## 16. 오류 처리

- 선택되지 않은 Candidate Decision: `PlanningRequiresSelectedCandidate`
- run에 고정된 resource bytes를 찾을 수 없음: `PlanningResourceVersionUnavailable`
- export되지 않은 run의 import: `PlanningPackageNotExported`
- 이미 export된 run에 다른 package bytes: `ImmutableRecordConflict`
- package 구성 해시 불일치: `PlanningPackageTampered`
- draft의 run 또는 package hash 불일치: `PlanningDraftMismatch`
- 1 MiB를 넘는 draft: `PlanningDraftTooLarge`
- schema 오류: `PlanningSchemaViolation`
- 존재하지 않는 fact ref: `UnknownFactReference`
- binding 없는 template slot: `PlanningBindingMismatch`
- template의 직접 숫자·날짜: `UnboundFigureLiteral`
- field와 맞지 않는 표시 style: `UnsupportedDisplayStyle`
- 파생값 단독 표시: `DerivedFactDisplayViolation`
- 공통·목표 rubric 결과 누락: `IncompleteRubricReview`
- 공통 사실 안전 criterion 실패 proposal 선택: `PlanningFactSafetyFailed`
- 중복 목표 또는 잘못된 slide position: `PlanningStructureViolation`
- hard validation 실패 run 선택: `PlanningProposalNotReviewable`
- rubric fail인데 예외 사유 없는 선택: `QualityOverrideReasonRequired`
- 이미 종료된 run 재결정: `PlanningRunAlreadyDecided`

검증 오류는 가능한 모든 항목을 안정적인 순서로 모아 `validation_report.json`과 `planning.import_rejected`에 기록한다. 파일 또는 DB 기술 오류는 command 전체를 실패시키고 JSONL에 남긴다.

## 17. 테스트 완료 기준

다음을 자동 테스트한다.

- 설정 우선순위와 `%LOCALAPPDATA%` 기본 경로
- 서로 다른 worktree에서 같은 사용자 설정과 DB 경로 사용
- package JSON canonicalization과 manifest hash 재현성
- resource lock과 version 파일 SHA-256 일치
- run 생성 후 resource가 달라졌을 때 export 차단
- package 파일 하나를 변조하면 import 차단
- DB row가 없는 동일 orphan package 채택과 다른 orphan package 격리
- 다른 run/package의 draft 재사용 차단
- malformed JSON과 schema violation 보고서
- proposal 1~3개, 목표 중복, 정확히 7장과 position 검증
- 존재하지 않는 `{fact_id, field}`와 rubric criterion 차단
- template slot과 binding의 일대일 대응 및 직접 숫자·날짜 차단
- text fact의 exact 표시, field별 formatter, `20,000,000 → 2천만 원` 표시와 파생 금액 구성 요소 병기
- hard validation 오류의 예외 승인 불가
- 공통 사실 안전 criterion 실패의 예외 승인 불가
- 공통·해당 목표 rubric 결과를 모두 제출하지 않은 결정 차단
- 목표 criterion 전체 pass 선택
- criterion fail 선택 시 예외 사유와 audit 필수
- 재작업 시 root/parent 연결, 조상 피드백 누적과 이전 artifact 불변성
- 같은 command ID 재시도의 멱등성
- accepted raw draft와 canonical proposal의 hash·크기 기록
- Content Brief가 선택된 Planning Proposal 없이는 생성되지 않음
- Content Brief에 목표·각도·hook·7장·CTA·분석 연결 키 고정
- 정상 사건의 DB audit와 기술 rollback의 JSONL 로그 분리
- 예상 가능한 planning command 거절의 DB audit 및 실패 시 JSONL fallback
- 기존 source, fact, candidate 테스트 회귀 없음
- production Python module은 읽기·쓰기 책임을 분리하고 파일당 300줄 미만을 지향

완료 시 임시 SQLite DB에서 `candidate-decide → planning-create → planning-export → planning-import → planning-decide → brief-create` 흐름을 실제 파일 패키지로 실행할 수 있어야 한다.
