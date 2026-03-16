# advanced-creator.py

`data/data.json`의 이슈를 Jira에 업로드하면서 Epic→Story→Task 계층 관계를 자동으로 연결합니다.

---

## creator.py와의 차이

| 항목 | `creator.py` | `advanced-creator.py` |
|------|:---:|:---:|
| 이슈 생성 | O | O |
| Epic Link (Story → Epic 연결) | X | **O** |
| issueLink (Task → Story 연결) | X | **O** |
| 생성 순서 보장 (Epic→Story→Task) | X | **O** |
| `_meta` 계층 정보 활용 | X | **O** |
| Story Points 필드 자동 감지 | X | **O** |
| 담당자 자동 주입 (본인) | X | **O** |
| HTTP 429 Rate Limit 자동 재시도 | X | **O** |

> 계층 관계 없이 이슈만 빠르게 올릴 때는 [`creator.py`](creator.md)를 사용합니다.

---

## 전제 조건: data.json의 `_meta` 구조

`advanced-creator.py`는 각 이슈의 `_meta` 필드로 부모-자식 관계를 파악합니다.
`/jira-plan` 커맨드로 생성된 `data.json`에는 이 정보가 자동으로 포함됩니다.

```json
[
  {
    "_meta": { "role": "epic", "id": "epic-auth" },
    "fields": {
      "summary": "사용자 인증 시스템 구축",
      "issuetype": { "name": "Epic" },
      "customfield_10011": "사용자 인증",
      ...
    }
  },
  {
    "_meta": { "role": "story", "id": "story-login", "parent_id": "epic-auth" },
    "fields": {
      "summary": "**[사용자]** 는 이메일로 로그인할 수 있다",
      "issuetype": { "name": "Story" },
      ...
    }
  },
  {
    "_meta": { "role": "task", "id": "task-jwt", "parent_id": "story-login" },
    "fields": {
      "summary": "[백엔드] JWT 토큰 발급 API 구현",
      "issuetype": { "name": "Task" },
      ...
    }
  }
]
```

| `_meta` 필드 | 설명 | 필수 대상 |
|-------------|------|----------|
| `role` | `"epic"` / `"story"` / `"task"` | 전체 |
| `id` | 파일 내 고유 식별자 (임의 문자열) | 전체 |
| `parent_id` | 부모 이슈의 `_meta.id` | Story, Task |

> `_meta` 필드는 Jira API에 전송되지 않습니다. 실행 시 자동으로 제거됩니다.

---

## 실행 흐름

### 0단계: 런타임 초기화

스크립트 시작 시 Jira API를 호출해 두 가지 정보를 자동으로 확인합니다.

| 초기화 항목 | API | 설명 |
|------------|-----|------|
| **SP 필드 ID** | `GET /rest/api/2/field` | `"Story Points"` 이름의 커스텀 필드 ID 자동 탐색 |
| **본인 accountId** | `GET /rest/api/2/myself` | `JIRA_EMAIL` 계정의 Jira 내부 ID 조회 |

- `JIRA_SP_FIELD` 환경변수가 설정되어 있으면 자동 감지를 생략합니다.
- accountId 조회 실패 시 담당자 미지정으로 계속 진행합니다.

### 1단계: Epic 생성

- `_meta.role == "epic"`인 이슈를 순서대로 Jira에 생성합니다.
- 생성 성공 시 `_meta.id → Jira key` 매핑을 내부에 저장합니다.
  - 예: `"epic-auth"` → `"PROJ-1"`
- 생성 실패 시 경고 메시지를 출력하고 계속 진행합니다 (하위 Story에 Epic Link 미연결 가능).

### 2단계: Story 생성 + Epic Link 연결

- 각 Story의 `_meta.parent_id`로 부모 Epic의 Jira key를 조회합니다.
- 이슈 생성 시 `fields.{JIRA_EPIC_LINK_FIELD}` 값을 Epic의 Jira key로 주입합니다.
- 담당자(`assignee.accountId`)와 SP 필드를 자동 주입합니다.
- 결과: Jira 보드에서 Story가 해당 Epic 하위에 표시됩니다.

### 3단계: Task 생성 + issueLink 연결

- 각 Task의 `_meta.parent_id`로 부모 Story의 Jira key를 조회합니다.
- Task 생성 후, `POST /rest/api/2/issueLink`로 Task↔Story 간 **Relates** 링크를 생성합니다.
- 담당자(`assignee.accountId`)와 SP 필드를 자동 주입합니다.
- 결과: Jira 이슈 상세 화면의 "연결된 이슈" 섹션에 표시됩니다.

---

## 콘솔 출력 예시

```
[advanced-creator] 파일: data.json
프로젝트: PROJ | Epic Link 필드: customfield_10014

Jira 설정 초기화 중...
  담당자: your@email.com (712020:xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx)
  SP 필드: customfield_10031

처리 예정: 6개 (Epic: 1, Story: 2, Task: 3)

── [1/3] Epic 생성 ──
  ▶ [Epic] 사용자 인증 시스템 구축
    ✅ PROJ-1

── [2/3] Story 생성 ──
  ▶ [Story] **[사용자]** 는 이메일로 로그인할 수 있다
    ✅ PROJ-2
    🔗 Epic Link → PROJ-1

── [3/3] Task 생성 ──
  ▶ [Task] [백엔드] JWT 토큰 발급 API 구현
    ✅ PROJ-3
    🔗 Relates → PROJ-2

==================================================
완료! 총 3개 이슈 생성됨
==================================================
  epic-auth     → PROJ-1
  story-login   → PROJ-2
  task-jwt      → PROJ-3
```

> `SP 필드: customfield_10031` — 자동 감지된 값입니다. 인스턴스마다 다를 수 있으며, `JIRA_SP_FIELD` 환경변수로 고정할 수 있습니다.

---

## SP 필드 자동 감지

`advanced-creator.py`는 시작 시 `GET /rest/api/2/field`로 `"Story Points"` 이름의 필드를 탐색하여 실제 ID를 사용합니다.
`data.json`에는 항상 `customfield_10016`으로 작성하면 되며, 스크립트가 실행 시점에 올바른 ID로 자동 리맵핑합니다.

```
data.json: "customfield_10016": 5
    ↓ 자동 감지 결과: customfield_10031
API 전송: "customfield_10031": 5
```

직접 지정하려면 `.env`에 추가합니다:

```env
JIRA_SP_FIELD=customfield_10031
```

---

## 담당자 자동 주입

`JIRA_EMAIL` 계정의 Jira `accountId`를 `GET /rest/api/2/myself`로 조회하여 모든 이슈에 자동으로 주입합니다.

- `data.json`의 `fields.assignee`가 이미 있으면 해당 값을 유지합니다.
- 조회 실패 시 담당자 미지정으로 생성됩니다 (스크립트는 계속 실행).

---

## Epic Link 필드 ID 확인

`JIRA_EPIC_LINK_FIELD`는 Jira 인스턴스마다 다를 수 있습니다.
기본값 `customfield_10014`가 동작하지 않으면 아래 방법으로 실제 ID를 확인합니다.

**방법 1: 기존 이슈에서 조회**

```bash
curl -u your@email.com:YOUR_API_TOKEN \
  "https://yourteam.atlassian.net/rest/api/2/issue/PROJ-1?expand=names" \
  | python -m json.tool
```

응답 JSON에서 `"Epic Link"` 또는 `"customfield_10014"` 키를 찾습니다.

**방법 2: 전체 필드 목록 조회**

```bash
curl -u your@email.com:YOUR_API_TOKEN \
  "https://yourteam.atlassian.net/rest/api/2/field" \
  | python -m json.tool | grep -A2 -i "epic"
```

확인 후 `.env`의 `JIRA_EPIC_LINK_FIELD` 값을 업데이트합니다.

---

## 오류 대처

| 증상 | 원인 | 해결 |
|------|------|------|
| `⚠️ Epic Link 미연결` | `parent_id` 없거나 Epic 생성 실패 | `build_json.py`로 `_meta` 구조 확인 |
| `⚠️ Epic N개 생성 실패` | Epic API 오류 | `[API 4xx]` 메시지 확인 후 `.env` 및 필드값 점검 |
| `⚠️ issueLink 미연결` | Story 생성 실패 또는 `parent_id` 오류 | 콘솔에서 Story ✅ 여부 확인 |
| `[API 400]` | 필드값 타입 오류 | `build_json.py --validate`로 사전 검증 |
| `[API 401]` | 인증 실패 | `.env`의 이메일, API 토큰 재확인 |
| `[429] Rate limit` | 짧은 시간 대량 생성 | 자동 재시도 동작 (콘솔에 대기 시간 출력) |
| `customfield_10014` 관련 오류 | Epic Link 필드 ID 불일치 | 위의 "Epic Link 필드 ID 확인" 참고 |
| SP가 Jira에 표시 안 됨 | SP 필드 ID 불일치 | `JIRA_SP_FIELD` 직접 지정 또는 자동 감지 로그 확인 |
| `담당자: ⚠️ 조회 실패` | `JIRA_EMAIL` 계정 조회 불가 | `.env` 이메일 값 및 API 토큰 권한 확인 |
| `파일을 찾을 수 없습니다` | `data/data.json` 미존재 | `/jira-plan` 실행 또는 파일 직접 작성 |
