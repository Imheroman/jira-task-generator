# Jira 이슈 자동화 파이프라인

개발 계획 텍스트를 입력하면 AI가 Epic/Story/Task 이슈로 분해하고,
Jira REST API를 통해 계층 관계까지 자동으로 생성하는 파이프라인입니다.

---

## 빠른 시작

```bash
# 1. 개발 계획 입력 → data/data.json 자동 생성 (Claude Code 슬래시 커맨드)
/jira-plan {개발 계획 텍스트}

# 2. 생성된 data.json 유효성 검증
python scripts/build_json.py

# 3. Jira 업로드 (Epic→Story→Task 계층 링크 포함)
python advanced-creator.py
```

> **Claude Code 없이 사용할 경우**: `data/data.json`을 직접 작성한 후 2번부터 실행합니다.
> `data/template.json`을 참고해 형식을 맞춰주세요.

---

## 준비사항

### 1. Python 패키지 설치

```bash
pip install requests python-dotenv
```

### 2. `.env` 파일 설정

프로젝트 루트에 `.env` 파일을 생성하고 아래 값을 채워주세요.

```env
JIRA_DOMAIN=myteam.atlassian.net
JIRA_EMAIL=your@email.com
JIRA_API_TOKEN=your_api_token
JIRA_PROJECT_KEY=PROJ
JIRA_EPIC_LINK_FIELD=customfield_10014  # 선택
JIRA_SP_FIELD=customfield_10016         # 선택 (미입력 시 자동 감지)
```

| 변수 | 필수 | 설명 |
|------|:----:|------|
| `JIRA_DOMAIN` | ✅ | Jira 도메인 (`xxxxx.atlassian.net` 형식) |
| `JIRA_EMAIL` | ✅ | Jira 로그인 이메일 (담당자 자동 주입에도 사용) |
| `JIRA_API_TOKEN` | ✅ | Jira API 토큰 ([발급 방법](https://id.atlassian.com/manage-profile/security/api-tokens)) |
| `JIRA_PROJECT_KEY` | ✅ | 프로젝트 키 (Jira 보드 URL에서 확인) |
| `JIRA_EPIC_LINK_FIELD` | — | Epic Link 커스텀 필드 ID (기본: `customfield_10014`, [확인 방법](doc/advanced-creator.md#epic-link-필드-id-확인)) |
| `JIRA_SP_FIELD` | — | Story Points 필드 ID (미입력 시 `GET /rest/api/2/field`로 **자동 감지**) |

> `JIRA_EPIC_LINK_FIELD`와 `JIRA_SP_FIELD`는 Jira 인스턴스마다 다를 수 있습니다.
> `JIRA_SP_FIELD`는 보통 생략해도 자동으로 찾아줍니다.

---

## 파이프라인 흐름

```
[입력] 개발 계획 텍스트
        │
        ▼
/jira-plan 커맨드 (Claude Code)
        │  AI가 Epic/Story/Task 계층으로 분해
        │  유저 스토리 형식, 스토리 포인트, 우선순위 자동 부여
        │  이슈 간 부모-자식 관계를 _meta 필드로 정의
        ▼
data/data.json 생성
        │
        ▼
python scripts/build_json.py  ← 검증 (오류 있으면 여기서 수정)
        │  필수 필드 존재 여부
        │  스토리 포인트 피보나치 준수
        │  _meta 계층 관계 무결성 확인
        ▼
python advanced-creator.py  ← Jira 업로드
        │
        ├─ [초기화] SP 필드 자동 감지 + 본인 accountId 조회
        │
        ├─ [1/3] Epic 생성  →  Jira key 기록 (예: PROJ-1)
        │
        ├─ [2/3] Story 생성  →  Epic Link 자동 주입 (Story가 Epic 하위에 표시)
        │           담당자(본인) + SP 자동 주입
        │
        └─ [3/3] Task 생성  →  Story에 Relates 링크 연결
                │   담당자(본인) + SP 자동 주입
                ▼
        [완료] Jira에 계층 구조 이슈 생성
```

### `data.json`이 핵심입니다

파이프라인 전체는 `data/data.json` 파일을 중심으로 동작합니다.
각 이슈에는 `_meta` 필드가 포함되며, 이 정보로 계층 관계를 계산합니다.

```json
[
  { "_meta": { "role": "epic",  "id": "epic-auth" },                          "fields": { "summary": "사용자 인증 시스템", ... } },
  { "_meta": { "role": "story", "id": "story-login", "parent_id": "epic-auth" }, "fields": { "summary": "로그인 기능",         ... } },
  { "_meta": { "role": "task",  "id": "task-jwt",    "parent_id": "story-login" }, "fields": { "summary": "JWT 발급 API",      ... } }
]
```

`advanced-creator.py`는 이 `_meta` 정보를 읽어 Epic → Story → Task 순서로 생성하고,
각 이슈의 Jira key를 받아 다음 단계의 링크 연결에 활용합니다.

---

## 스크립트 설명

| 스크립트 | 역할 | 상세 |
|---------|------|------|
| `advanced-creator.py` | Epic→Story→Task 계층 링크 포함 Jira 업로드 **(권장)** | [상세 보기](doc/advanced-creator.md) |
| `creator.py` | 단순 Jira 업로드 (계층 링크 없음) | [상세 보기](doc/creator.md) |
| `scripts/build_json.py` | data.json 검증 및 이슈 현황 리포트 | [상세 보기](doc/build_json.md) |

---

## 관련 문서

| 문서 | 대상 |
|------|------|
| [`doc/advanced-creator.md`](doc/advanced-creator.md) | 계층 링크 업로더 동작 흐름 및 오류 대처 |
| [`doc/creator.md`](doc/creator.md) | 기본 업로더 사용 시나리오 |
| [`doc/build_json.md`](doc/build_json.md) | 검증 항목 목록, 리포트 해석법 |
| [`data/jira-guide.md`](data/jira-guide.md) | 팀원 공유용 Jira 이슈 작성 가이드 |
| [`CLAUDE.md`](CLAUDE.md) | Claude Code 파이프라인 전체 맥락 (Claude 전용) |
