# 20~30대 정책정보 Instagram 반자동 콘텐츠 파이프라인 기획서

- 문서 버전: 1.1
- 작성일: 2026-08-18
- 상태: 사용자 검토 대기
- 대상 계정: 신규 Instagram Business 계정

## 1. 목적

정부·공공기관·지자체·금융 관련 정보를 수집해 20~30대에게 실제로 도움이 되는 정책, 지원금, 취업, 세금, 금융 정보를 카드뉴스와 스토리로 전달한다.

계정의 장기적인 신뢰와 유용성을 우선하며, 단순 조회수보다 저장·공유·실질적인 질문과 팔로우 전환을 중요하게 평가한다. 완전 무인 게시가 아니라 사람의 주제 선택과 최종 승인을 필수로 하는 반자동 시스템을 만든다.

## 2. 핵심 원칙

1. LLM은 수집 원문에서 곧바로 게시 문안을 쓰지 않는다.
2. 모든 콘텐츠는 `Source Record → Verified Fact → Content Brief` 중간데이터를 거친다.
3. 금액·날짜·자격조건에는 공식 출처와 근거 문장을 연결한다.
4. 뉴스는 후보 발견에 사용할 수 있지만, 사실 확정은 공식 원문을 우선한다.
5. 확인되지 않은 정보는 추측하지 않고 `unknown`으로 남긴다.
6. 사람이 선택하지 않은 주제는 제작하지 않는다.
7. 사람이 실제로 검수한 export 바이트만 승인하고 게시한다.
8. 승인된 export, Caption 또는 게시 manifest가 바뀌면 해당 매체의 승인은 자동 무효화한다.
9. Canva 화면 자동화가 예상과 다르면 임의로 진행하지 않고 중단한다.
10. 저장과 공유를 최우선 성과로 보되 댓글·팔로우·도달·조회도 함께 평가한다.

## 3. MVP 범위

### 포함

- 정부24, 고용24, 국세청, 금융위원회, 지자체, 뉴스 등에서 후보 수집
- 본문 추출, 정규화, 중복 제거
- 20~30대 관련성·공식 출처·행동 가능 기간의 하드 필터와 원시 속성 기록
- 공식 원문 기반 사실검증과 출처 보존
- 마감일순 후보 최대 5개 추천 및 사람의 주제 선택
- 7장 카드뉴스 기획·문안·이미지 자산 생성
- 최초 10건의 Canva 수동 제작과 이후 Cowork 자동화 시도
- Canva 자동화 실패 시 같은 Production Package를 이용한 수동 제작 fallback
- 카드뉴스와 연결된 10~15초 단일 영상 스토리 제작
- 라이선스가 확인된 배경음악을 스토리 영상에 사전 합성
- 로컬 검수 화면에서 승인·수정 요청·주제 폐기
- 승인된 카드뉴스 게시 후 스토리 게시
- Instagram 인사이트와 댓글 수집
- 성과 및 사람 피드백을 점수화·템플릿 개선에 반영

### MVP 제외

- 릴스 자동 제작과 게시
- AI 생성 영상과 TTS를 혼합한 릴스
- 가상머신 운영
- Instagram 음악·설문·링크 등 앱 내부 스티커 자동 구성
- 댓글 완전 자동 답변
- 사람 승인 없는 자동 게시
- 여러 에이전트의 동시 Canva 조작

제외 항목은 MVP 안정화 이후 단계적으로 추가한다.

## 4. 전체 흐름

```text
[1. Source Collector]
정부24 / 고용24 / 국세청 / 금융위 / 지자체 / 뉴스
        ↓
[2. Normalize + Dedup]
본문 추출 / 날짜·대상·혜택 구조화 / 중복 제거
        ↓
[3. Candidate Filter]
20~30대 관련성 / 공식 출처 / 행동 가능 기간
        ↓
[4. Candidate Review] ★
필터 통과 후보 최대 5개를 마감일순 제시 / 사람이 선택 또는 제외
        ↓
[5. Fact Checker]
공식 원문 확인 / 항목별 근거 연결 / 검증 상태 부여
        ↓
[6. Content Planner + Copy Generator]
Content Brief / 7장 카드 / Caption / Hashtag / 스토리 대본
        ↓
[7. Asset Generator]
이미지 / 배경 / 아이콘 / 라이선스 음원 선택
        ↓
[8. Canva Production]
수동 또는 Cowork 편집 / 카드뉴스 / 10~15초 스토리 / export
        ↓
[9. Human Approval] ★
실제 export 바이트 검수 / 승인 / 수정 요청 / 주제 폐기
        ↓
[10. Instagram Publisher]
카드뉴스 게시 / 성공 확인 / 스토리 게시
        ↓
[11. Analytics + Comment Feedback]
저장 / 공유 / 댓글 / 팔로우 / 도달 / 조회 / 운영 품질
        ↓
[12. Scoring & Template Improvement]
주 단위 가중치 조정 / 반복 문제 개선
```

## 5. 역할 분담과 한 PC 운영

### ChatGPT Work

- 자료 수집과 후보 정리
- 중간데이터 생성
- 사실검증 보조와 근거 연결
- 콘텐츠 기획·문안·이미지 프롬프트 생성
- Canva용 Production Package 생성
- 검수 피드백에 따른 재작업 지시 생성

### Claude Cowork

- 최초 수동 제작 10건 이후 사용하는 Canva 화면 조작자
- 지정 템플릿 복제
- 이미지·문구·자막·음원 적용
- 카드뉴스와 스토리 내보내기
- 결과물을 export 단계로 전달하고, 실패하면 사람이 동일 패키지로 수동 완성

### 사람

- 후보 주제 선택
- 사실·문안·디자인·스토리 검수
- 수정 요청 또는 주제 폐기
- 최종 게시 승인
- 초기에 댓글 답변 초안 승인
- Work 작업이 끝난 뒤 Cowork를 직접 시작하는 순차 실행 트리거

### PC 운영 규칙

- MVP는 가상머신 없이 한 PC에서 실행한다.
- Canva 작업 중에는 PC의 마우스·키보드·전면 화면을 Cowork에 맡긴다.
- 자동화 전용 브라우저 프로필을 사용하며 개인 이메일·금융·민감한 탭과 분리한다.
- Work 완료를 사람이 확인한 뒤 Cowork를 시작하며 두 에이전트의 동시 Canva 실행을 운영 규칙으로 금지한다.
- 절전 모드를 피하고 Canva, 에이전트 데스크톱 앱, 네트워크 연결을 유지한다.
- MVP 안정화 후 같은 PC 안의 가상머신 이전을 검토한다.

## 6. 중간데이터 모델

### 6.1 Source Record

수집된 원문과 수집 이력을 보존한다.

```json
{
  "source_id": "src_20260818_001",
  "publisher": "기관명",
  "source_type": "official",
  "title": "원문 제목",
  "url": "https://example.go.kr/...",
  "published_at": "2026-08-17",
  "collected_at": "2026-08-18T09:00:00+09:00",
  "body_text": "추출된 본문",
  "normalized_body_text": "검증과 offset 계산에 사용하는 정규화 본문",
  "normalizer_version": "ko-policy-normalizer-v1",
  "content_hash": "sha256:...",
  "normalized_content_hash": "sha256:...",
  "license": {
    "license_type": "KOGL_TYPE_1",
    "commercial_use": true,
    "derivative_use": true,
    "attribution_required": true,
    "license_url": "https://example.go.kr/copyright",
    "license_checked_at": "2026-08-18T09:00:00+09:00"
  },
  "status": "active"
}
```

`source_type`은 `official`, `local_government`, `news`, `other`로 구분한다. 뉴스는 후보 탐색용이며 핵심 사실에는 가능하면 공식 출처를 연결한다.

### 6.2 Verified Fact

정책의 사실 단위와 각 근거를 저장한다.

```json
{
  "fact_id": "fact_20260818_001",
  "policy_name": "정책명",
  "target": {
    "age": "만 19~34세",
    "region": "전국",
    "income": "조건 설명",
    "other_conditions": []
  },
  "benefit": {
    "type": "cash_or_financial",
    "amount_text": "최대 120만 원",
    "amount_min": null,
    "amount_max": 1200000
  },
  "application": {
    "start_at": "2026-08-01",
    "end_at": "2026-08-31",
    "method": "온라인 신청",
    "url": "https://example.go.kr/apply"
  },
  "exclusions": [],
  "evidence": [
    {
      "field": "benefit.amount_max",
      "source_id": "src_20260818_001",
      "source_content_hash": "sha256:...",
      "normalizer_version": "ko-policy-normalizer-v1",
      "start_offset": 1320,
      "end_offset": 1364,
      "quote": "시스템이 정규화된 원문 offset으로 생성한 문장",
      "verified_at": "2026-08-18T10:00:00+09:00"
    }
  ],
  "verification_status": "verified"
}
```

`quote`는 LLM이 자유롭게 작성하지 않는다. LLM은 정규화된 `body_text`의 `start_offset`과 `end_offset`을 제안하고, 시스템이 해당 범위를 잘라 quote를 생성한다. 정규화 후 quote가 원문에 존재하지 않거나 구조화된 숫자를 원문에서 역검증할 수 없으면 `verified`로 승격하지 않는다. 핵심 값이 없을 때는 임의 보완하지 않고 `null` 또는 `unknown`을 사용한다.

### 6.3 Content Brief

검증된 사실을 콘텐츠 제작에 사용할 수 있도록 편집한다.

```json
{
  "brief_id": "brief_20260818_001",
  "fact_id": "fact_20260818_001",
  "audience": "20~30대 중 해당 조건을 만족하는 사람",
  "angle": "신청 대상 여부를 빠르게 확인",
  "hook_candidates": [
    "청년이라면 최대 120만 원, 대상부터 확인하세요"
  ],
  "must_include": [
    "지원 금액",
    "대상 조건",
    "신청 마감일",
    "공식 신청 경로"
  ],
  "prohibited_claims": [
    "누구나 받을 수 있다는 표현",
    "확정되지 않은 지급 보장 표현"
  ],
  "source_display": {
    "publisher": "기관명",
    "checked_at": "2026-08-18",
    "url": "https://example.go.kr/..."
  }
}
```

카피 생성기는 Verified Fact와 Content Brief만 사용하며, 근거 없는 수치·조건·혜택을 추가할 수 없다.

## 7. 수집·정규화·중복 제거

- 수집 시 원문 URL, 게시일, 수정일, 수집일, 본문 해시를 저장한다.
- 같은 URL의 본문 해시가 바뀌면 변경된 출처로 표시하고 관련 콘텐츠를 재검토한다.
- 제목 유사도만이 아니라 정책명, 기관, 대상, 신청기간, 핵심 혜택을 이용해 중복을 판단한다.
- 같은 정책을 여러 뉴스가 다뤄도 하나의 정책 후보로 묶고 공식 원문을 대표 근거로 선택한다.
- 종료된 정책은 후보에서 제외하되 분석과 중복 방지를 위해 기록은 보존한다.
- 접근 실패, 동적 페이지, PDF, 첨부파일 등 추출 실패 유형을 구분해 기록한다.
- 정규화된 evidence quote가 해당 Source Record의 정규화된 `body_text`에 실제 존재하는지 substring으로 검사한다.
- 금액·날짜·연령·소득 숫자는 한국어 단위와 쉼표를 정규화한 뒤 evidence quote에서 역검증한다.
- quote 존재 검사나 숫자 역검증이 실패하면 Verified Fact 승격과 콘텐츠 제작을 차단한다.
- 공공누리 유형과 출처 페이지의 저작권 조건을 수집 시점에 저장한다.
- 공식 자료의 사실은 자체 문장으로 요약하고, 원문 이미지·도표·문구의 직접 재사용은 라이선스가 허용할 때만 한다.

## 8. 후보 필터와 콜드스타트

MVP 초기에는 근거 없는 정밀도를 피하기 위해 100점 가중치와 감점 모델을 사용하지 않는다. 다음 하드 필터를 모두 통과한 후보만 제시한다.

1. 20~30대에게 직접 해당하거나 명확한 실생활 관련성이 있다.
2. 핵심 사실을 확인할 수 있는 공식 출처가 하나 이상 존재한다.
3. 게시 후 독자가 행동할 수 있는 시간이 남아 있다.

행동 가능 기간은 고정 7일이 아니라 다음 식으로 판정한다.

```text
남은 신청기간 ≥ 예상 제작시간 + 게시 지연 + 독자 행동 여유
```

기본값은 총 72시간으로 두되, 당일 제작·게시할 수 있고 긴급한 가치가 큰 후보는 사람이 예외 승인할 수 있다. 신청 종료, 공식 정보 철회, 출처 불명확, 기존 게시물과 실질적으로 같은 후보는 제외한다.

통과 후보는 마감일이 가까운 순서로 최대 5개를 보여준다. 다음 원시 속성을 점수 없이 함께 표시하고 저장한다.

- 대상 연령·지역·소득조건
- 혜택 금액과 혜택 유형
- 신청 시작일·마감일·남은 시간
- 공식 출처 수와 최종 확인일
- 외부 검색·뉴스 관심 신호
- 기존 콘텐츠와의 중복 여부
- 사람이 선택하거나 제외한 이유

첫 30개 게시물은 원시 선택·성과 데이터를 수집하는 기간으로 둔다. 이후 실제 선택 패턴과 성과 분포를 분석한 뒤 점수 항목과 가중치를 별도 설계한다. 초기 문서에 임의 배점을 고정하지 않는다.

## 9. 콘텐츠 구조

### 9.1 카드뉴스 7장

기본 구조는 다음과 같으며 정책 특성에 따라 제목은 바꿀 수 있지만 사실 필드는 유지한다.

1. Hook: 가장 중요한 혜택과 대상
2. 정책 개요: 무엇을 지원하는가
3. 대상: 나이·지역·신분 조건
4. 추가 조건: 소득·재산·제외조건
5. 혜택: 금액·기간·지원 방식
6. 신청: 기간·방법·필요사항
7. 요약과 CTA: 마감일·공식 출처·저장 유도

카드마다 제목, 본문, 강조어, 이미지 지시, 근거 필드를 포함한다. 금액·날짜·대상은 Verified Fact와 자동 대조한다.

### 9.2 Caption과 Hashtag

- Caption은 핵심 요약, 대상, 신청기간, 주의사항, 공식 출처, 확인 기준일을 포함한다.
- 조건에 따라 결과가 달라질 수 있음을 명시한다.
- 과도한 해시태그 반복보다 정책 분야·대상·지역 중심으로 제한한다.
- “무조건”, “전원 지급”, “놓치면 손해”처럼 근거 없는 확정·공포 표현을 금지한다.

### 9.3 스토리

- 1080×1920 비율의 10~15초 단일 영상으로 제작한다.
- 카드뉴스에서 검증된 Hook, 대상, 혜택, 마감일만 사용한다.
- 권장 시간 구성:
  - 0~3초: Hook
  - 3~8초: 대상과 핵심 혜택
  - 8~12초: 신청 마감일
  - 12~15초: 카드뉴스 확인 CTA
- 카드뉴스 게시 성공을 확인한 뒤 스토리를 게시한다.
- MVP에서는 음악·설문·링크 등 Instagram 앱 내부 스티커에 의존하지 않는다.

## 10. Production Package

한 콘텐츠의 제작 입력과 바이너리 결과를 하나의 패키지로 관리한다. JSON은 에이전트 간 교환과 불변 스냅샷에 사용하며 상태의 원본 저장소로 사용하지 않는다.

```text
content/{content_id}/
├─ source-record.json
├─ verified-fact.json
├─ content-brief.json
├─ card-copy.json
├─ story-manifest.json
├─ caption.json
├─ assets/
├─ licenses/
└─ exports/
   ├─ feed/
   └─ story/
```

검수 화면은 별도 preview를 만들지 않고 `exports/`의 실제 파일을 그대로 제공한다. 각 export는 `content_id`, 역할, 순서, MIME 유형, 생성시각, 파일 크기, SHA-256을 가진다.

### 10.1 상태 저장소

한 PC의 상태 원본은 WAL 모드의 SQLite 파일 하나로 관리한다. 오케스트레이터만 DB 상태를 변경하며 Work와 Cowork는 DB에 직접 쓰지 않는다.

| 테이블 | 책임 |
|---|---|
| `content` | 콘텐츠 ID, 현재 버전, 후보 속성, 구조화 데이터 |
| `source_record` | 원문, 해시, 수집시각, 라이선스 |
| `artifact` | 로컬 경로·객체 키·역할·순서·SHA-256 |
| `state_transition` | 이전·새 상태, 시각, 실행 주체, 이유 |
| `approval` | 매체별 승인 manifest 해시와 승인자·승인시각 |
| `publish_attempt` | pending부터 원격 게시 결과까지의 복구 정보 |
| `metric_snapshot` | 시점별 원시 인사이트 |
| `feedback` | 사람 검수와 댓글 분류 결과 |

구조화된 Source Record, Verified Fact, Content Brief는 versioned JSON으로 `content`와 `source_record`에 저장하고 필요하면 파일 스냅샷도 남긴다. 바이너리는 임시 파일에 완전히 기록한 뒤 같은 볼륨에서 원자적으로 이름을 바꾸고, 그다음 DB 트랜잭션으로 `artifact`에 등록한다. WAL은 DB 크래시 복구를 돕지만 파일과 DB의 원자성을 대신하지 않는다.

### 10.2 승인 manifest

피드와 스토리는 별도 승인 단위로 관리한다.

```text
feed_approved_hash
= SHA256(정렬된 카드 PNG 해시 + Caption 바이트 + Hashtag 바이트)

story_approved_hash
= SHA256(story MP4 바이트)
```

승인 후 manifest 구성요소가 하나라도 바뀌면 해당 매체의 승인만 무효화한다. 스토리 수정이 이미 승인된 피드에 영향을 주지 않도록 분리한다.

## 11. Canva 제작

- Canva를 최종 편집 도구로 사용하며 HTML/CSS로 카드 이미지를 렌더링하지 않는다.
- 피드 카드, 스토리, 표지에 각각 고정 템플릿과 명명 규칙을 둔다.
- 최초 10건은 사람이 Canva에서 수동 제작해 템플릿, 분량, 글자 크기, 스토리 전환을 안정화한다.
- 10건 이후 Cowork가 Production Package의 지시와 자산만 사용해 같은 작업을 자동화한다.
- 템플릿 요소의 위치나 이름을 찾지 못하면 작업을 중단하고 `needs_attention`으로 전환한다.
- 글자 잘림, 안전영역 침범, 낮은 대비, 누락된 출처, 빈 이미지 슬롯을 내보내기 전에 점검한다.
- Cowork가 실패하면 예외가 아니라 정상 fallback으로 사람이 동일 Production Package를 수동 완성한다.
- Work 완료 확인 후 사람이 Cowork를 실행하며 동시 실행 잠금은 MVP에서 구현하지 않는다.
- 실제 계정으로 Canva Connect API 인증, 기존 design export, Autofill 권한을 확인하는 짧은 feasibility 검사를 먼저 수행한다.
- Autofill은 지속 이용에 Canva Enterprise가 필요하므로 Canva Pro 기반 MVP의 필수 경로로 두지 않는다.
- design ID를 안정적으로 확보할 수 있으면 화면의 다운로드 버튼 대신 Canva Export API로 PNG와 MP4를 내보낸다.
- 검수자는 Canva 편집 화면이나 thumbnail이 아니라 export API 또는 수동 export로 생성된 실제 파일을 확인한다.

## 12. 음원 라이브러리

“저작권 없음”이라는 표현 대신 실제 라이선스 조건을 기록한다. 우선순위는 퍼블릭 도메인·CC0 또는 상업적 소셜미디어 이용이 명확하게 허용된 로열티 프리 음원이다.

```json
{
  "track_id": "bgm_001",
  "file": "bright_information.mp3",
  "source_url": "https://example.com/track",
  "license_type": "CC0",
  "commercial_use": true,
  "attribution_required": false,
  "license_proof": "licenses/bgm_001.pdf",
  "downloaded_at": "2026-08-18",
  "mood": ["밝음", "정보", "빠름"]
}
```

- 다운로드 당시의 라이선스 화면, 약관 또는 구매 영수증을 보관한다.
- 개인 이용만 허용되거나 상업적 이용 여부가 불명확한 음원은 사용하지 않는다.
- 출처 표시가 필요한 음원은 Caption 또는 별도 고지에 반영한다.
- 스토리 영상에 음원을 미리 합성해 완성된 MP4로 내보낸다.

## 13. 검수·승인·피드백

### 13.1 상태 흐름

```text
queued
→ candidate_selected
→ fact_verifying
→ verified
→ package_ready
→ canva_editing
→ draft_ready
→ export_requested
→ exported
→ awaiting_review
   ├─ changes_requested → 해당 재작업 단계
   ├─ discarded
   └─ approved
       → staging_upload
       → publishing_feed
       → feed_published
       → publishing_story
       → published
```

오류 상태는 `needs_attention`, `publish_failed`, `analytics_failed`로 구분한다.

### 13.2 로컬 검수 화면

다음 항목을 한 화면에서 확인한다.

- `exports/feed/`에 저장된 실제 카드 PNG 전체
- `exports/story/`에 저장된 실제 10~15초 MP4
- Caption과 Hashtag
- 정책명·금액·대상·마감일
- 근거 문장과 공식 출처 링크
- 이전 버전과 변경점
- `승인`, `수정 요청`, `주제 폐기` 작업

이 화면은 콘텐츠 렌더러가 아니라 Canva export 결과를 그대로 제공하고 상태를 변경하는 관리 화면이다. thumbnail이나 별도 preview는 승인 근거로 사용하지 않는다. 승인 시 피드와 스토리의 manifest 해시를 각각 `approval`에 저장한다.

### 13.3 피드백 데이터

```json
{
  "feedback_id": "feedback_001",
  "content_id": "content_001",
  "version": 2,
  "target": "card_03",
  "category": "copy",
  "issue": "too_much_text",
  "severity": "medium",
  "comment": "신청 조건을 세 줄 이내로 줄여주세요.",
  "requested_action": "revise",
  "created_at": "2026-08-18T19:00:00+09:00"
}
```

피드백 유형별 이동 경로는 다음과 같다.

| 유형 | 이동 단계 |
|---|---|
| 사실·출처 오류 | Fact Checker |
| 과장·가독성·문안 문제 | Content Planner 또는 Copy Generator |
| 카드 디자인 문제 | Canva Operator |
| 자막·전환·음량 문제 | Story 제작 |
| 내보내기·업로드 실패 | 해당 기술 단계 |
| 주제 부적합 | 후보 선택 또는 폐기 |

자동 수정은 최대 2회까지 허용한다. 계속 실패하면 `needs_attention`으로 전환하고 사람이 직접 수정한다. 사실 오류는 카드뉴스와 스토리 승인을 모두 무효화하며, 디자인이나 음원 문제는 영향받는 결과물만 재작업한다.

## 14. 게시와 오류 처리

- 게시자는 승인된 정확한 export manifest 해시만 받아들인다.
- Cowork에는 게시 권한을 주지 않는다.
- 카드뉴스 게시 성공을 확인한 뒤 스토리를 게시한다.
- 중복 방지 키는 `SHA256(content_id + approved_hash + media_type)`으로 계산한다.
- 같은 `approved_hash`의 기존 pending 또는 성공 기록이 있으면 새 외부 호출을 시작하지 않는다.
- 이전 버전의 불명확한 publish attempt가 해결되기 전에는 수정된 새 버전도 게시하지 않는다.
- 일시적 네트워크·서버 오류만 제한적으로 재시도하며 인증, 권한, 형식 오류는 즉시 사람에게 알린다.
- 카드뉴스 성공 후 스토리만 실패하면 카드뉴스는 유지하고 스토리만 재시도한다.
- 원문 변경, 신청 종료, 승인 후 파일 변경이 감지되면 게시를 차단한다.
- 토큰과 비밀정보는 프롬프트·JSON·로그에 저장하지 않고 운영체제 자격증명 저장소나 환경별 비밀 저장소를 사용한다.

### 14.1 게시용 이미지·영상 호스팅

Instagram Content Publishing API가 가져갈 수 있도록 export를 공개 접근 가능한 HTTPS URL로 제공한다. MVP 기본 저장소는 Cloudflare R2의 비공개 버킷과 presigned GET URL이다.

```text
승인된 로컬 export
→ R2 비공개 버킷 업로드
→ 충분한 만료시간의 presigned GET URL 발급
→ URL 접근성·Content-Type·파일 크기 사전 검사
→ Meta container 생성
→ 게시·복구 기간 종료 후 원격 객체 삭제
```

R2 object key에도 `content_id`, `approved_hash`, `media_type`, 순서를 포함한다. URL은 최소 24시간 유효하게 발급하고, 객체는 게시 복구를 위해 기본 7일간 유지한다. 로컬 원본은 보존 정책에 따라 별도로 유지한다.

### 14.2 게시 시도와 불명확한 응답 복구

외부 호출 전에 SQLite 트랜잭션으로 `publish_attempt(status='pending')`를 먼저 기록한다. 다음 필드를 단계별로 갱신한다.

- `content_id`, `media_type`, `approved_hash`, idempotency key
- 요청 시작시각과 마지막 갱신시각
- Caption 전체 해시와 앞부분
- R2 object key와 presigned URL
- 카드별 child container ID와 parent container ID
- publish 요청 여부, 반환 media ID, API 오류

상태는 다음 순서로 진행한다.

```text
pending
→ container_creating
→ container_created
→ publish_requested
→ published
```

응답이 불명확하면 다음 순서로 복구한다.

1. 저장된 container ID의 상태를 조회한다.
2. 게시 요청시각 이후의 최근 소유 미디어를 조회한다.
3. 미디어 유형, 게시시각, Caption 해시·앞부분, carousel 항목 수를 대조한다.
4. 하나만 일치하면 성공으로 복구하고 media ID를 저장한다.
5. 일치 항목이 없고 충분한 대기시간이 지난 경우에만 재시도를 허용한다.
6. 후보가 여러 개이거나 Caption이 없는 스토리를 유일하게 식별할 수 없으면 자동 재시도하지 않고 `needs_attention`으로 보낸다.

### 14.3 토큰과 권한 수명주기

- 실제 토큰은 운영체제 자격증명 저장소에만 둔다.
- SQLite에는 토큰 값이 아닌 계정 ID, 권한 범위, `expires_at`, `last_checked_at`만 기록한다.
- 게시 전 계정 연결, 필요한 권한, 토큰 유효성을 사전 검사한다.
- 하루 한 번 만료와 권한 상태를 점검하고 만료 임박 시 사람에게 알린다.
- 갱신이나 재인증 실패 시 게시 큐를 중단하고, 사람이 재인증한 뒤 명시적으로 재개한다.

### 14.4 게시 후 사실 오류 정정

캐러셀 이미지는 게시 후 같은 게시물에서 교체할 수 없다고 전제한다. 오류는 다음 등급으로 처리한다.

| 등급 | 예시 | 처리 |
|---|---|---|
| 경미 | 의미를 바꾸지 않는 오탈자 | 가능한 경우 Caption 정정, 이력 기록 |
| 중요 | 대상·금액·마감일 오류 | 추가 홍보 중단, Caption 최상단 정정, 정정 스토리 게시 |
| 중대 | 독자에게 금전·신청 피해 가능 | 게시물 삭제 여부를 사람이 즉시 결정, 정정 게시, 관련 예약 콘텐츠 중단 |

모든 정정은 발견시각, 최초 출처, 영향 범위, 결정자, 조치, 수정시각, 재발 방지 항목을 기록한다. 사실검증 규칙의 구조적 결함으로 판단되면 새 콘텐츠 게시 전체를 일시 중단한다.

## 15. 성과 측정

### 15.1 초기 원시 성과데이터

첫 30개 게시물에는 합성 성과점수와 고정 가중치를 적용하지 않는다. 다음 원시 값을 시점별로 저장한다.

- 도달, 조회, 저장, 공유, 댓글
- 프로필 방문, 팔로우
- 스토리 답장과 navigation 계열 지표
- 게시 주제, Hook, 형식, 게시시각
- 사람의 수정 횟수와 직접 편집시간

저장률·공유율 등 도달 기반 비율은 참고용으로 계산할 수 있지만 표본 부족 표시를 붙이고 후보 정렬이나 자동 가중치 변경에 사용하지 않는다. API에서 지원되지 않는 미디어별 지표는 `not_available`로 남기며 다른 지표로 임의 추정하지 않는다.

30개 게시 후 원시 수치와 비율의 분포, 중앙값, 도달 구간을 기준선으로 확정한다. 그때 저장과 공유를 주요 가치 신호로, 의미 있는 댓글과 팔로우를 관계·성장 신호로 사용하되 실제 데이터 없이 35/20/15 같은 비중을 미리 고정하지 않는다.

### 15.2 운영 품질지표

- 게시된 콘텐츠의 사실 오류 건수: 목표 0
- 첫 검수 승인률
- 콘텐츠당 평균 수정 횟수
- 후보 선택부터 검수 대기까지의 제작시간
- 사람의 직접 편집시간
- 피드 및 스토리 게시 성공률
- 같은 오류 유형의 반복 횟수

### 15.3 수집 시점

- 게시 직후 게시 ID와 상태 저장
- 게시 후 약 24시간 성과 스냅샷 저장
- 피드는 게시 후 7일 성과 스냅샷 추가
- 스토리는 만료 전에 성과를 수집
- 주 단위로 주제·Hook·템플릿·길이별 성과 비교

### 15.4 운영·성과 판단 시점

- 10개 게시: 제작시간, 사실 오류, 수동 수정시간, 게시 성공률을 평가한다.
- 최초 10개 수동 제작 후 10회의 Cowork 자동화 시도에서 성공률과 수동 복구시간을 측정한다.
- Cowork 성공률이 80% 미만이거나 실패 후 수동 복구시간 중앙값이 15분을 넘으면 화면 자동화를 정상 경로에서 제외하고 수동 제작을 유지한다.
- 콘텐츠당 사람의 직접 작업시간 중앙값이 10개 게시 후에도 30분을 넘으면 제작 범위나 템플릿을 축소한다.
- 승인되지 않은 게시 또는 중복 게시가 한 번이라도 발생하면 Publisher를 즉시 중단하고 원인을 해결하기 전 재개하지 않는다.
- 중대한 사실 오류가 한 번이라도 발생하면 영향 범위의 게시를 중단하고 검증 규칙을 수정한다.
- 30개 게시: 계정의 최초 성과 기준선을 확정하며 이 시점만으로 계정을 중단하지 않는다.
- 다음 15개: 주제 또는 Hook 중 변수 하나만 바꿔 첫 개선 실험을 한다.
- 다음 15개: 다른 변수 하나로 두 번째 개선 실험을 한다.
- 총 60개 이후에도 저장·공유·의미 있는 댓글·팔로우 중 어떤 신호도 기준선보다 개선되지 않고 운영비용도 감당하기 어렵다면 계정 방향 전환 또는 중단을 검토한다.

절대 저장 수 하나를 중단 기준으로 사용하지 않는다. 도달 자체가 부족하면 콘텐츠 가치와 배포 문제를 구분해 진단한다.

## 16. 댓글 피드백

댓글은 다음 범주로 분류한다.

- 추가 질문
- 신청 의향
- 이해하기 어려움
- 사실 오류 제보
- 정책 경험 공유
- 긍정 반응
- 불만·반대 의견
- 광고·스팸

처리 원칙은 다음과 같다.

- 댓글은 관심도 신호이며 사실 근거로 사용하지 않는다.
- 오류 제보는 공식 원문으로 재검증하고 확인 전 사실데이터를 수정하지 않는다.
- 동일 질문이 3회 이상 나오면 FAQ나 후속 콘텐츠 후보로 등록한다.
- 반복되는 혼란은 문안·카드 구조 개선 항목으로 등록한다.
- 부정적 감정만으로 후보 우선순위를 낮추지 않는다.
- 스팸과 의미 없는 댓글은 학습에서 제외한다.
- MVP에서는 답변 초안까지만 자동 생성하고 사람이 승인한 답변만 게시한다.

## 17. 성과 해석 규칙

| 관찰 | 해석 및 조치 |
|---|---|
| 도달 높음, 저장 낮음 | Hook은 강하지만 실용성이 약할 수 있으므로 정보 밀도 점검 |
| 도달 낮음, 저장 높음 | 주제는 유지하고 표지·Hook·게시 시점 개선 |
| 저장 높음, 팔로우 낮음 | 계정 소개와 팔로우 CTA 개선 |
| 댓글 질문 많음 | 설명 부족 또는 후속 콘텐츠 수요로 분류 |
| 스토리 반응 낮음 | 첫 3초, 자막량, 전환 속도, 음량 점검 |
| 수정 요청 반복 | 해당 프롬프트 또는 Canva 템플릿 개선 |

후보 선정 규칙과 템플릿을 한 번에 바꾸지 않는다. 어떤 변경이 효과를 냈는지 알 수 있도록 한 실험에서는 핵심 변수 하나만 변경한다.

## 18. 실패 처리

| 실패 | 처리 |
|---|---|
| 원문 접근 실패 | 재수집 예약, 다른 공식 경로 탐색, 검증 전 제작 금지 |
| 사실 간 출처 충돌 | 더 최신의 공식 원문 우선, 해소되지 않으면 후보 보류 |
| evidence quote·숫자 역검증 실패 | `verified` 승격 차단, 사람이 원문과 offset 확인 |
| Canva 요소 탐색 실패 | 화면 조작 중단, 스크린샷과 단계 기록, 동일 패키지로 수동 제작 |
| 내보내기 파일 누락·손상 | 게시 차단, 해당 결과물만 다시 내보내기 |
| R2 업로드·URL 접근 실패 | 게시 차단, Content-Type·만료·공개 접근 확인 후 재업로드 |
| Meta 인증·권한 오류 | 자동 재시도 금지, 토큰과 권한 점검 요청 |
| 게시 응답 불명확 | pending 복구 절차 수행, 유일하게 미게시가 확인될 때만 재시도 |
| 승인 없는 게시·중복 게시 | Publisher 즉시 중단, 원인 해결과 사람 승인 전 재개 금지 |
| 분석 수집 실패 | 게시물은 유지, 분석 작업만 재시도 |
| 승인 후 원문 변경 | 승인 취소, 사실검증부터 재실행 |

모든 실패는 `content_id`, 단계, 입력 버전, 오류 코드, 마지막 성공 상태, 재시도 횟수와 함께 기록한다.

## 19. 검증과 테스트 전략

### 데이터 테스트

- 날짜, 금액, 연령, 지역, 소득조건 정규화 테스트
- 같은 정책의 여러 기사와 공고를 묶는 중복 제거 테스트
- 모든 핵심 사실에 근거가 연결됐는지 검사
- evidence의 source hash와 normalizer version이 현재 Source Record와 같고, offset이 범위 안에 있으며 시스템 생성 quote가 `normalized_body_text`의 substring인지 검사
- `amount_max=1200000`이면 근거에서 `120만`, `1,200,000`, `1200000` 등 동치 표기를 찾는 숫자 역검증
- 날짜·연령·소득 숫자의 정규화 및 근거 역검증
- `verified`가 아닌 사실이 제작 단계로 넘어가지 않는지 검사
- Source Record의 공공누리 유형과 상업·변형·출처표시 조건 검사

### 콘텐츠 테스트

- 7장 구조와 필수 필드 존재 검사
- 카드 문안의 금액·날짜·대상과 Verified Fact 자동 대조
- 금지 표현과 근거 없는 확정 표현 검사
- 출처 기관과 확인일 표시 검사

### 제작 테스트

- Canva 템플릿의 글자 잘림, 빈 슬롯, 안전영역, 대비 점검
- 스토리 길이, 비율, 자막 구간, 음원 라이선스 연결 검사
- 동일 패키지를 반복 실행해 중복 프로젝트가 생기지 않는지 확인
- 검수 화면이 별도 preview가 아니라 실제 export 파일을 제공하는지 확인
- 첫 10회 Cowork 시도의 성공률과 수동 복구시간 기록

### 승인·게시 테스트

- 미승인 버전 게시 차단
- 피드·스토리 manifest의 export 또는 Caption 변경 시 해당 승인만 취소
- SQLite를 강제 종료한 뒤 WAL 기반 상태와 artifact 등록의 크래시 복구
- 외부 호출 전에 pending 레코드가 존재하는지 확인
- 모의 API 실패에 대한 재시도와 중복 게시 방지
- publish 응답 유실 시 container와 최근 미디어 대조 복구
- 이전 pending이 남아 있을 때 새 버전 게시 차단
- 카드뉴스 성공·스토리 실패 부분복구

### 분석 테스트

- 24시간·7일 스냅샷 저장
- 지원되지 않는 지표를 `not_available`로 보존
- 첫 30개 게시에서 합성 성과점수와 자동 가중치 변경이 실행되지 않는지 확인
- 댓글 스팸 제외 및 오류 제보의 검증 큐 이동

## 20. MVP 완료 기준

다음 조건을 모두 만족하면 MVP를 완료한 것으로 본다.

1. 매일 수집된 후보를 정규화·중복 제거하고 하드 필터를 통과한 후보를 마감일순으로 최대 5개 제시할 수 있다.
2. 사람이 후보 하나를 선택하거나 제외할 수 있다.
3. 모든 핵심 사실에 공식 출처와 원문 offset 근거가 연결되고 quote·숫자 역검증을 통과한다.
4. Verified Fact 없이 카피와 Canva 제작이 시작되지 않는다.
5. 선택된 주제로 7장 카드뉴스와 10~15초 스토리를 수동 제작하고, 첫 10건 후에는 Cowork 자동화를 시도할 수 있다.
6. export된 실제 PNG·MP4를 로컬 화면에서 확인하고 승인·수정 요청·주제 폐기를 할 수 있다.
7. 피드백 유형에 맞는 단계로 재작업이 돌아간다.
8. 승인되지 않았거나 승인 manifest와 다른 export·Caption은 게시되지 않는다.
9. 카드뉴스 게시 성공 후 스토리를 게시하고 부분 실패를 복구할 수 있다.
10. 승인된 export를 R2에 올리고 Meta가 접근 가능한 HTTPS URL을 만들 수 있다.
11. 게시 후 원시 성과와 댓글을 수집하고 첫 30개에는 임의 가중치를 적용하지 않는다.
12. approved hash 기반으로 같은 콘텐츠의 중복 게시가 방지되고 불명확한 pending을 복구할 수 있다.
13. 토큰 만료·권한 상태를 사전 검사하고 실패 시 게시 큐를 중단할 수 있다.
14. 사실 오류가 발견되면 중요도에 따라 Caption 정정·정정 스토리·삭제 판단 절차를 실행할 수 있다.

## 21. 단계별 로드맵

### 1단계: 정보 파이프라인

수집, 라이선스 기록, 정규화, 중복 제거, 원문 역검증, 후보 하드 필터, 사람의 주제 선택을 구현한다.

### 2단계: 카드뉴스 제작

Content Brief, 7장 문안, 이미지 자산, Canva 템플릿, Production Package를 구현하고 최초 10개를 수동 제작한다.

### 3단계: 검수와 게시

SQLite 상태 저장소, Canva Export API 가능성 확인, 실제 export 검수, 매체별 승인 manifest, R2 호스팅, Meta API 게시와 pending 복구를 구현한다.

### 4단계: 스토리

10~15초 단일 영상, 라이선스 음원, 카드뉴스 이후 순차 게시를 구현한다.

### 5단계: Canva 화면 자동화

수동 제작으로 안정화된 템플릿을 Cowork로 10회 자동화하고 성공률과 복구시간을 측정한다. 기준을 충족하지 못하면 수동 제작을 정상 경로로 유지한다.

### 6단계: 분석과 개선

인사이트·댓글 원시 데이터 수집, 30개 기준선, 15개 단위 개선 실험과 템플릿 개선을 구현한다.

### 7단계: 후속 확장

릴스, TTS, 카드 애니메이션, AI 영상 혼합을 추가한다. 운영이 안정되고 PC 사용 충돌이 문제가 될 때 같은 컴퓨터의 가상머신으로 이전한다.

## 22. 선택한 접근과 제외한 대안

선택한 방식은 SQLite 상태 저장소와 구조화된 Production Package를 중심으로 Work, 사람, Cowork를 명시적으로 직렬 연결하는 방식이다. Canva 수동 제작을 정상 fallback으로 유지하고, 검수·승인은 실제 export 바이트에 적용한다.

- 원문에서 바로 LLM 카피 생성: 사실 누락과 환각 추적이 어려워 제외
- HTML/CSS 이미지 렌더러: 사용자의 편집 방식과 맞지 않아 제외
- Canva Connect Autofill: 화면 조작을 없앨 수 있어 feasibility 검사는 수행하지만, 지속 이용에 Enterprise가 필요해 Canva Pro MVP의 필수 경로에서는 제외
- Canva 화면 자동화 단독 경로: 실패가 전체 게시를 막지 않도록 수동 제작 fallback을 정상 경로로 유지
- Work와 Cowork 동시 Canva 조작: 사람의 순차 트리거로 대체
- 초기 완전 무인 게시: 정책정보의 정확성 위험 때문에 제외
- 처음부터 릴스 포함: 영상·TTS·자막·저작권 복잡도가 커서 후속 단계로 분리
- 처음부터 가상머신 사용: MVP 운영을 단순화하기 위해 후속 단계로 분리

## 23. 외부 인터페이스 참고

- Meta 공식 Instagram API 개요 및 게시·인사이트: https://www.postman.com/meta/instagram/overview
- Meta 공식 Instagram Content Publishing 문서: https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api
- Meta 공식 Instagram Media Insights 문서: https://www.postman.com/meta/instagram/request/23987686-0089d9e0-6141-4f69-a967-9d4c1c277ec9
- Meta 공식 Instagram 이미지 컨테이너 문서: https://www.postman.com/meta/instagram/request/23987686-f4b5a72d-a125-4080-8968-93de1a549e68
- Canva 공식 Autofill 문서: https://www.canva.dev/docs/connect/api-reference/autofills/
- Canva 공식 Export API 문서: https://www.canva.dev/docs/connect/api-reference/exports/create-design-export-job/
- Cloudflare R2 presigned URL 문서: https://developers.cloudflare.com/r2/api/s3/presigned-urls/
- 공공누리 이용 안내: https://www.kogl.or.kr/info/userGuide.do
- OpenAI ChatGPT Work: https://learn.chatgpt.com/docs/get-started-with-work
- OpenAI Computer Use: https://learn.chatgpt.com/docs/computer-use
- Anthropic Cowork 시작 문서: https://support.claude.com/en/articles/13345190-get-started-with-claude-cowork
- Anthropic Cowork 컴퓨터 사용: https://support.claude.com/en/articles/14128542-let-claude-use-your-computer-in-cowork

외부 API·제품 기능과 권한은 구현 시점의 공식 문서를 다시 확인하고 버전을 고정한다.
