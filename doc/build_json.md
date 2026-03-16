# build_json.py

`data/data.json`의 유효성을 검사하고 이슈 현황 리포트를 출력합니다.
Jira 업로드 전에 실행하여 오류를 사전에 확인하는 것을 권장합니다.

---

## 사용법

```bash
# 기본 검증 (data/data.json 자동 참조)
python scripts/build_json.py

# 특정 파일 검증
python scripts/build_json.py path/to/file.json

# 검증 전용 (파일 변경 없음)
python scripts/build_json.py --validate data/data.json

# 검증 통과 시 Epic→Story→Task 순서로 정렬 후 저장
python scripts/build_json.py --sort data/data.json
```

---

## 검증 항목

### 필수 필드

모든 이슈의 `fields`에 아래 키가 존재해야 합니다.

| 필드 | 설명 |
|------|------|
| `summary` | 이슈 제목 |
| `description` | 이슈 설명 |
| `issuetype` | 이슈 타입 객체 (`{"name": "Epic"}` 형식) |
| `priority` | 우선순위 객체 (`{"name": "High"}` 형식) |
| `customfield_10016` | 스토리 포인트 (숫자) |

> **`customfield_10016`에 대하여**: `data.json`에서는 항상 `customfield_10016`으로 작성합니다.
> `advanced-creator.py`는 실행 시 실제 인스턴스의 SP 필드 ID를 자동 감지하여 올바른 키로 리맵핑합니다.

### 허용 값 범위

| 필드 | 허용 값 |
|------|---------|
| `issuetype.name` | `Epic`, `Story`, `Task` |
| `priority.name` | `Highest`, `High`, `Medium`, `Low`, `Lowest` |
| `customfield_10016` (스토리 포인트) | `1`, `2`, `3`, `5`, `8`, `13` (피보나치만 허용) |

### Epic 전용

- `customfield_10011` (Epic Name) 필드가 필수입니다.

### `_meta` 무결성

`advanced-creator.py`에서 계층 링크를 올바르게 생성하려면 `_meta`가 정확해야 합니다.

| 검증 항목 | 설명 |
|----------|------|
| `_meta.role` 존재 여부 | `"epic"` / `"story"` / `"task"` 중 하나 |
| `_meta.id` 존재 여부 | 파일 내 고유 식별자 |
| Story/Task의 `_meta.parent_id` 존재 여부 | 부모 이슈 참조 |
| `parent_id`가 실제 `_meta.id`를 참조하는지 | "끊어진 참조" 감지 |

---

## 리포트 출력 예시

```
=======================================================
  Jira data.json 검증 리포트
=======================================================

[이슈 현황]
  Epic  :   2개  (총 SP: 26)
  Story :   6개  (총 SP: 28)
  Task  :  12개  (총 SP: 32)
  전체  :  20개

[우선순위 분포]
  High      : 8개
  Medium    : 10개
  Low       : 2개

결과: 검증 통과
=======================================================
```

오류가 있을 경우:

```
[오류] 3개 발견
  - 이슈 #3 (로그인 기능 구현): 필수 필드 누락 - customfield_10016
  - 이슈 #5: SP=4이 피보나치(1,2,3,5,8,13)가 아님
  - 이슈 #7: Story/Task에 _meta.parent_id 누락

결과: 검증 실패
```

---

## 오류 유형 및 대처

| 오류 메시지 | 원인 | 해결 |
|------------|------|------|
| `필수 필드 누락` | `fields`에 필수 키 없음 | 해당 이슈에 필드 추가 |
| `허용되지 않는 issuetype` | `Epic`/`Story`/`Task` 외 값 | 값 수정 |
| `SP=N이 피보나치가 아님` | 4, 6, 7, 9, 10 등 비피보나치 값 | 1, 2, 3, 5, 8, 13 중 선택 |
| `_meta.parent_id 누락` | Story/Task에 부모 미지정 | `parent_id` 추가 |
| `끊어진 parent_id 참조` | `parent_id`에 해당하는 `id` 없음 | `id`/`parent_id` 값 일치 여부 확인 |
| `_meta 필드 누락` | `_meta` 없는 이슈 | `_meta` 추가 (advanced-creator 사용 시 필수) |
| `customfield_10011(Epic Name) 누락` | Epic에 Epic Name 필드 없음 | Epic 이슈에 `customfield_10011` 추가 |

---

## `--sort` 옵션

검증 통과 후 파일을 Epic → Story → Task 순서로 재정렬하여 저장합니다.
`advanced-creator.py`는 내부적으로 역할별로 분리하므로 업로드 결과에는 영향 없지만,
파일 가독성과 사람이 직접 검토할 때 순서가 명확해지는 이점이 있습니다.

```bash
# 검증 + 정렬 저장 (오류 없을 때만 저장됨)
python scripts/build_json.py --sort data/data.json
```
