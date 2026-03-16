# creator.py

`data/data.json`의 이슈를 Jira에 순서대로 단순 업로드하는 기본 스크립트입니다.
이슈 간 계층 링크(Epic Link, issueLink)는 생성하지 않습니다.

---

## advanced-creator.py와 비교

| 항목 | `creator.py` | `advanced-creator.py` |
|------|:---:|:---:|
| 이슈 생성 | O | O |
| 계층 링크 자동 연결 | **X** | O |
| `_meta` 필드 활용 | **X** | O |
| 생성 순서 보장 | **X** | O |

> 프로덕션 환경에서 Epic/Story/Task 계층이 필요한 경우 [`advanced-creator.py`](advanced-creator.md)를 사용하세요.

---

## 사용 시나리오

- 계층 관계 없는 독립 이슈(Bug, 개선사항 등)를 빠르게 올릴 때
- Jira API 연결이나 `.env` 설정을 테스트할 때
- `_meta` 필드 없이 작성된 이슈를 업로드할 때

---

## 실행 흐름

```
data/data.json 읽기
        │
        ▼
이슈 배열인지 단일 이슈인지 판별
        │
        ├─ 배열 → 순서대로 각 이슈 처리
        │
        └─ 단일 이슈 → 단건 처리
                │
                ▼
        project key 미기재 시 .env의 JIRA_PROJECT_KEY 자동 주입
                │
                ▼
        Jira REST API 호출 (POST /rest/api/2/issue)
                │
                ▼
        성공/실패 콘솔 출력
```

---

## 콘솔 출력 예시

```
1. [data.json] 파일에서 Jira 형식의 데이터를 읽어옵니다...
2. 기본 타겟 스페이스: PROJ
3. 데이터 로드 완료. Jira 서버로 요청을 전송합니다...

--- 이슈 #1 생성 시도 ---
[성공] Jira 이슈 생성됨! (사용자 인증 시스템 구축)
👉 생성된 이슈 Key: PROJ-1

--- 이슈 #2 생성 시도 ---
[성공] Jira 이슈 생성됨! (로그인 기능 구현)
👉 생성된 이슈 Key: PROJ-2
```

---

## 제한사항

- **Epic Link 미생성**: Story가 Epic에 연결되지 않아 Jira 보드에서 분리되어 표시됩니다.
- **issueLink 미생성**: Task와 Story 간 연결 관계가 없습니다.
- **`_meta` 무시**: `_meta` 필드가 있어도 계층 정보로 활용하지 않습니다.
- **생성 순서 미보장**: 파일 내 순서 그대로 생성하므로, Task가 부모 Story보다 먼저 생성될 수 있습니다.
