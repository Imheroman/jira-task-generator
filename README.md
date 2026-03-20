# Jira 이슈 자동 생성기

`data/data.json`에 이슈 데이터를 작성하면, Epic/Story/Task 계층 관계를 자동으로 연결하여
Jira에 일괄 업로드하는 도구입니다.

---

## 빠른 시작

```bash
# 1. 환경 설정
cp .env.example .env   # .env 파일 생성 후 값 입력

# 2. 패키지 설치
pip install requests python-dotenv

# 3. data/data.json 작성
#    - JSON 구조와 필드 설명: 아래 "data.json 작성법" 섹션 참고
#    - 이슈 작성 규칙 (SP, 우선순위, 유저 스토리 형식 등): data/jira-writing-rules.md
#    - 단일 이슈 JSON 템플릿: data/template.json

# 4. 검증 (업로드 전 필수 권장)
#    업로드는 실제 Jira 이슈를 생성하며, 오류가 있어도 이미 생성된 이슈는 롤백되지 않습니다.
#    필드 누락, parent_id 오타 등을 사전에 잡아 반쪽짜리 업로드를 방지합니다.
python scripts/build_json.py

# 5. Jira 업로드
python advanced-creator.py
```

---

## 1. 환경 설정 (.env)

프로젝트 루트에 `.env` 파일을 생성하고 아래 값을 채워주세요.
`.env.example`을 복사하면 편합니다.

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
| `JIRA_DOMAIN` | O | Jira 도메인 (`xxxxx.atlassian.net` 형식) |
| `JIRA_EMAIL` | O | Jira 로그인 이메일 (담당자 자동 배정에도 사용) |
| `JIRA_API_TOKEN` | O | Jira API 토큰 ([발급 링크](https://id.atlassian.com/manage-profile/security/api-tokens)) |
| `JIRA_PROJECT_KEY` | O | 프로젝트 키 (Jira 보드 URL에서 확인) |
| `JIRA_EPIC_LINK_FIELD` | - | Epic Link 커스텀 필드 ID (기본: `customfield_10014`) |
| `JIRA_SP_FIELD` | - | Story Points 필드 ID (미입력 시 자동 감지) |

> `JIRA_EPIC_LINK_FIELD`와 `JIRA_SP_FIELD`는 Jira 인스턴스마다 다를 수 있습니다.
> 확인 방법: `GET /rest/api/2/field` API 응답에서 해당 필드명 검색

---

## 2. data.json 작성법

`data/data.json`은 Jira에 업로드할 이슈 배열입니다.
각 이슈는 `_meta` (계층 정보)와 `fields` (Jira 필드)로 구성됩니다.

### 전체 구조 예시

```json
[
  {
    "_meta": { "role": "epic", "id": "epic-auth" },
    "fields": {
      "summary": "사용자 인증 시스템 구축",
      "description": "회원가입, 로그인, 토큰 관리를 포함하는 인증 시스템",
      "issuetype": { "name": "Epic" },
      "priority": { "name": "Highest" },
      "customfield_10011": "사용자 인증",
      "customfield_10016": 13
    }
  },
  {
    "_meta": { "role": "story", "id": "story-login", "parent_id": "epic-auth" },
    "fields": {
      "summary": "[인증] 이메일 로그인으로 서비스 접근",
      "description": "**[일반 사용자]** 는 [서비스를 이용하기] 위하여 [이메일과 비밀번호로 로그인] 할 것이다.",
      "issuetype": { "name": "Story" },
      "priority": { "name": "Highest" },
      "customfield_10016": 5
    }
  },
  {
    "_meta": { "role": "task", "id": "task-login-api", "parent_id": "story-login" },
    "fields": {
      "summary": "[BE] 로그인 API 엔드포인트 구현",
      "description": "완료 조건:\n1. POST /api/auth/login 엔드포인트 구현\n2. JWT 토큰 발급 및 반환\n3. 잘못된 자격 증명 시 401 응답",
      "issuetype": { "name": "Task" },
      "priority": { "name": "Highest" },
      "customfield_10016": 3
    }
  }
]
```

### `_meta` 필드 (계층 관계 정의)

`_meta`는 Jira에 전송되지 않으며, `advanced-creator.py`가 계층 링크를 생성할 때 사용합니다.

| 속성 | 설명 | 예시 |
|------|------|------|
| `role` | 이슈 타입 (`epic`, `story`, `task`) | `"story"` |
| `id` | 이슈 고유 식별자 (자유 형식) | `"story-login"` |
| `parent_id` | 부모 이슈의 `id` (Story→Epic, Task→Story) | `"epic-auth"` |

**계층 연결 규칙:**
- Epic: `parent_id` 불필요
- Story: `parent_id`에 소속 Epic의 `id`를 지정 → Epic Link 자동 연결
- Task: `parent_id`에 소속 Story의 `id`를 지정 → Relates 링크 자동 연결

### `fields` 필드 (Jira 이슈 데이터)

| 필드 | 필수 | 설명 |
|------|:----:|------|
| `summary` | O | 이슈 제목 |
| `description` | O | 이슈 설명 |
| `issuetype` | O | `{"name": "Epic"}`, `{"name": "Story"}`, `{"name": "Task"}` |
| `priority` | O | `{"name": "Highest/High/Medium/Low/Lowest"}` |
| `customfield_10016` | O | Story Points (피보나치: 1, 2, 3, 5, 8, 13) |
| `customfield_10011` | Epic만 | Epic Name (보드에 표시되는 짧은 이름) |

### 이슈 타입별 작성 요약

| 타입 | summary 형식 | description | SP |
|------|-------------|-------------|-----|
| **Epic** | 비즈니스 가치 중심 | 전체 목표 설명 | 8 또는 13 |
| **Story** | `[기능영역] 유저 스토리 제목` | `**[페르소나]** 는 [목적] 위하여 [활동] 할 것이다.` | 1~8 |
| **Task** | `[역할] 구체적 작업 내용` | 완료 조건 명시 | 1~5 |

> 단일 이슈 구조가 필요하면 `data/template.json`을 참고하세요.

---

## 3. 검증 (build_json.py)

업로드 전에 `data.json`의 유효성을 검사합니다.

```bash
# 기본 검증
python scripts/build_json.py

# 특정 파일 검증
python scripts/build_json.py data/data.json --validate

# Epic→Story→Task 순서로 정렬 후 저장
python scripts/build_json.py data/data.json --sort
```

**검증 항목:**
- 필수 필드 존재 여부 (summary, description, issuetype, priority, SP)
- issuetype 허용값 확인 (Epic / Story / Task)
- priority 허용값 확인 (Highest ~ Lowest)
- Story Points 피보나치 준수 (1, 2, 3, 5, 8, 13)
- Epic에 `customfield_10011` (Epic Name) 존재 여부
- `_meta` 계층 관계 무결성 (끊어진 parent_id 감지)

---

## 4. Jira 업로드 (advanced-creator.py)

검증을 통과한 `data/data.json`을 Jira에 업로드합니다.

```bash
python advanced-creator.py
```

### 실행 흐름

```
[초기화] SP 필드 자동 감지 + 본인 accountId 조회
    │
    ├─ [1/3] Epic 생성  →  Jira key 발급 (예: PROJ-1)
    │
    ├─ [2/3] Story 생성  →  Epic Link 자동 연결
    │         담당자(본인) + SP 자동 주입
    │
    └─ [3/3] Task 생성  →  Relates 링크로 Story에 연결
              담당자(본인) + SP 자동 주입
```

### 자동으로 처리되는 것들

- **project**: `.env`의 `JIRA_PROJECT_KEY`로 자동 설정 (data.json에 미포함 가능)
- **담당자**: `.env`의 `JIRA_EMAIL` 계정으로 자동 배정
- **Epic Link**: Story의 `_meta.parent_id` → Epic에 자동 연결
- **issueLink**: Task의 `_meta.parent_id` → Story에 Relates 링크 생성
- **SP 필드 매핑**: `customfield_10016` → 실제 SP 필드 ID로 자동 변환

---

## 트러블슈팅

### API 인증 실패 (401)
- `.env`의 `JIRA_EMAIL`과 `JIRA_API_TOKEN` 확인
- API 토큰은 비밀번호가 아닌 [Atlassian API 토큰](https://id.atlassian.com/manage-profile/security/api-tokens)

### Epic Link 연결 안 됨
- `JIRA_EPIC_LINK_FIELD` 값이 실제 인스턴스와 맞는지 확인
- next-gen 프로젝트는 Epic Link 대신 `parent` 필드를 사용할 수 있음

### Story Points 반영 안 됨
- `JIRA_SP_FIELD`를 `.env`에 명시적으로 지정해보세요
- `GET /rest/api/2/field` 응답에서 "Story Points" 또는 "Story point estimate" 검색

### Rate Limit (429)
- `advanced-creator.py`가 자동으로 `Retry-After` 헤더만큼 대기 후 재시도합니다

---

## 관련 문서

| 문서 | 설명 |
|------|------|
| [`data/jira-writing-rules.md`](data/jira-writing-rules.md) | 이슈 작성 규칙 (Epic/Story/Task 작성법, SP, 우선순위) |
| [`data/jira-guide.md`](data/jira-guide.md) | 팀 스프린트 운영 가이드 |
| [`doc/advanced-creator.md`](doc/advanced-creator.md) | 계층 링크 업로더 상세 동작 및 오류 대처 |
| [`doc/build_json.md`](doc/build_json.md) | 검증 항목 목록 및 리포트 해석법 |
