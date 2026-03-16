"""
advanced-creator.py - Epic → Story → Task 자동 링크 포함 Jira 이슈 생성기

creator.py와 달리 _meta 필드를 활용하여 이슈 간 계층 관계를 자동으로 설정합니다:
  - Story: Epic Link (customfield_10014) 자동 주입
  - Task:  issueLink (Relates) 자동 생성

사용법:
    python advanced-creator.py

환경변수 (.env):
    JIRA_DOMAIN          Jira 도메인 (예: myteam.atlassian.net)
    JIRA_EMAIL           Jira 계정 이메일
    JIRA_API_TOKEN       Jira API 토큰
    JIRA_PROJECT_KEY     프로젝트 키 (예: PROJ)
    JIRA_EPIC_LINK_FIELD Epic Link 필드 ID (기본: customfield_10014)
                         → GET /rest/api/2/field 로 실제 ID 확인 가능
    JIRA_SP_FIELD        Story Points 필드 ID (기본: 자동 감지)
                         → 수동 지정 시 자동 감지 생략
"""

import sys
import io

# Windows 콘솔 UTF-8 출력 처리
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import copy
import time
import requests
import json
import os
from dotenv import load_dotenv

load_dotenv()

JIRA_DOMAIN = os.getenv("JIRA_DOMAIN")
JIRA_EMAIL = os.getenv("JIRA_EMAIL")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY")

# customfield ID는 Jira 인스턴스마다 다를 수 있음
# GET /rest/api/2/issue/{issueKey}?expand=names 로 실제 ID 확인
EPIC_LINK_FIELD = os.getenv("JIRA_EPIC_LINK_FIELD", "customfield_10014")

# 런타임 초기화 (main 블록에서 설정)
_current_user_account_id = None  # 본인 accountId (GET /rest/api/2/myself)
_sp_field_id = None              # Story Points 필드 ID (자동 감지 또는 env override)

if not all([JIRA_DOMAIN, JIRA_EMAIL, JIRA_API_TOKEN, JIRA_PROJECT_KEY]):
    print("경고: .env 파일에 필요한 환경 변수가 누락되었습니다.")
    print("  필수: JIRA_DOMAIN, JIRA_EMAIL, JIRA_API_TOKEN, JIRA_PROJECT_KEY")


def load_json(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def _get(endpoint):
    """Jira REST API GET 요청. 성공 시 응답 dict/list 반환, 실패 시 None."""
    url = f"https://{JIRA_DOMAIN}/rest/api/2/{endpoint}"
    auth = (JIRA_EMAIL, JIRA_API_TOKEN)
    headers = {"Accept": "application/json"}
    try:
        response = requests.get(url, headers=headers, auth=auth)
        if response.status_code == 200:
            return response.json()
        return None
    except Exception as e:
        print(f"  [GET 오류] {e}")
        return None


def get_current_user_account_id():
    """JIRA_EMAIL 계정의 accountId 조회 (GET /rest/api/2/myself)."""
    result = _get("myself")
    return result.get("accountId") if result else None


def detect_sp_field_id():
    """Story Points 필드 ID 자동 감지. JIRA_SP_FIELD env override 우선."""
    override = os.getenv("JIRA_SP_FIELD", "")
    if override:
        return override
    fields = _get("field")
    if fields:
        for field in fields:
            if field.get("name", "").lower() in ("story points", "story point estimate"):
                return field["id"]
    return "customfield_10016"  # fallback


def _post(endpoint, payload):
    """Jira REST API POST 요청. 성공 시 응답 dict 반환, 실패 시 None."""
    url = f"https://{JIRA_DOMAIN}/rest/api/2/{endpoint}"
    auth = (JIRA_EMAIL, JIRA_API_TOKEN)
    headers = {"Accept": "application/json"}
    try:
        response = requests.post(url, json=payload, headers=headers, auth=auth)
        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 5))
            print(f"  [429] Rate limit. {retry_after}초 후 재시도...")
            time.sleep(retry_after)
            response = requests.post(url, json=payload, headers=headers, auth=auth)
        if response.status_code in (200, 201, 204):
            try:
                return response.json() if response.content else {}
            except ValueError:
                return {}
        print(f"  [API {response.status_code}] {response.text[:300]}")
        return None
    except Exception as e:
        print(f"  [요청 오류] {e}")
        return None


def create_issue(issue_data):
    """_meta 제거, project/SP/담당자 자동 주입 후 이슈 생성. 생성된 이슈 key 반환."""
    # _meta는 내부 메타데이터로 Jira API에 전송하지 않음
    payload = {k: v for k, v in issue_data.items() if k != "_meta"}
    if "fields" not in payload:
        payload["fields"] = {}
    if "project" not in payload["fields"]:
        payload["fields"]["project"] = {"key": JIRA_PROJECT_KEY}
    # SP 필드 리맵핑: data.json의 customfield_10016 → 감지된 실제 SP 필드 ID
    if _sp_field_id and _sp_field_id != "customfield_10016":
        if "customfield_10016" in payload["fields"]:
            payload["fields"][_sp_field_id] = payload["fields"].pop("customfield_10016")
    # 담당자 자동 주입: 본인 accountId (fields.assignee 미지정 시에만)
    if _current_user_account_id and "assignee" not in payload["fields"]:
        payload["fields"]["assignee"] = {"accountId": _current_user_account_id}
    return _post("issue", payload)


def create_issue_link(inward_key, outward_key, link_type="Relates"):
    """두 이슈 사이에 issueLink 생성 (Story ←Relates→ Task)."""
    payload = {
        "type": {"name": link_type},
        "inwardIssue": {"key": inward_key},
        "outwardIssue": {"key": outward_key},
    }
    result = _post("issueLink", payload)
    return result is not None


def process_issues(issues):
    """
    data.json 이슈 배열을 처리하여 Epic→Story(Epic Link)→Task(issueLink) 순으로 생성.

    처리 순서:
    1. Epic 생성 → _meta.id를 key로 실제 Jira key 저장
    2. Story 생성 → Epic Link (customfield_10014) 자동 주입
    3. Task 생성 → issueLink(Relates)로 부모 Story에 연결
    """
    key_map = {}  # _meta.id → 실제 Jira 이슈 key 매핑 테이블

    epics = [i for i in issues if i.get("_meta", {}).get("role") == "epic"]
    stories = [i for i in issues if i.get("_meta", {}).get("role") == "story"]
    tasks = [i for i in issues if i.get("_meta", {}).get("role") == "task"]
    others = [
        i for i in issues
        if i.get("_meta", {}).get("role") not in ("epic", "story", "task")
    ]

    total = len(epics) + len(stories) + len(tasks) + len(others)
    print(
        f"\n처리 예정: {total}개 "
        f"(Epic: {len(epics)}, Story: {len(stories)}, Task: {len(tasks)})\n"
    )

    def _create_and_track(issue, label):
        """이슈 생성 후 key_map에 등록. 생성된 Jira key 반환 (실패 시 None)."""
        meta = issue.get("_meta", {})
        summary = issue.get("fields", {}).get("summary", "제목없음")
        print(f"  ▶ [{label}] {summary[:55]}")
        result = create_issue(issue)
        if result:
            jira_key = result.get("key")
            if meta.get("id"):
                key_map[meta["id"]] = jira_key
            print(f"    ✅ {jira_key}")
            return jira_key
        print(f"    ❌ 생성 실패")
        return None

    # ── 1단계: Epic 생성 ──────────────────────────
    print("── [1/3] Epic 생성 ──")
    epic_failures = 0
    for issue in epics:
        if _create_and_track(issue, "Epic") is None:
            epic_failures += 1
    if epic_failures:
        print(f"  ⚠️  Epic {epic_failures}개 생성 실패 — 하위 Story에 Epic Link 미연결 발생 가능")

    # ── 2단계: Story 생성 (Epic Link 주입) ───────
    print("\n── [2/3] Story 생성 ──")
    for issue in stories:
        meta = issue.get("_meta", {})
        parent_id = meta.get("parent_id", "")
        parent_epic_key = key_map.get(parent_id)

        if parent_epic_key:
            # 원본 dict 변이 방지: Epic Link 필드는 복사본에만 주입
            issue = copy.deepcopy(issue)
            issue["fields"][EPIC_LINK_FIELD] = parent_epic_key
        else:
            print(f"  ⚠️  Epic Link 미연결 (parent_id '{parent_id}' 매핑 없음)")

        story_key = _create_and_track(issue, "Story")
        if story_key and parent_epic_key:
            print(f"    🔗 Epic Link → {parent_epic_key}")

    # ── 3단계: Task 생성 + issueLink 연결 ─────────
    print("\n── [3/3] Task 생성 ──")
    for issue in tasks:
        meta = issue.get("_meta", {})
        parent_id = meta.get("parent_id", "")
        parent_story_key = key_map.get(parent_id)

        task_key = _create_and_track(issue, "Task")
        if task_key and parent_story_key:
            ok = create_issue_link(parent_story_key, task_key)
            status = "🔗" if ok else "⚠️  링크 실패"
            print(f"    {status} Relates → {parent_story_key}")
        elif task_key and not parent_story_key:
            print(f"  ⚠️  issueLink 미연결 (parent_id '{parent_id}' 매핑 없음)")

    # ── 기타: _meta 없는 이슈 ─────────────────────
    if others:
        print("\n── [기타] _meta 없는 이슈 ──")
        for issue in others:
            _create_and_track(issue, "기타")

    # ── 완료 리포트 ───────────────────────────────
    print(f"\n{'=' * 50}")
    print(f"완료! 총 {len(key_map)}개 이슈 생성됨")
    print(f"{'=' * 50}")
    for meta_id, jira_key in key_map.items():
        print(f"  {meta_id:<25} → {jira_key}")
    print()


if __name__ == "__main__":
    target_file = os.path.join("data", "data.json")
    base_dir = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(base_dir, target_file)

    if not os.path.exists(file_path):
        print(f"파일을 찾을 수 없습니다: {file_path}")
        sys.exit(1)

    print(f"[advanced-creator] 파일: {os.path.basename(file_path)}")
    print(f"프로젝트: {JIRA_PROJECT_KEY} | Epic Link 필드: {EPIC_LINK_FIELD}")

    # ── 런타임 초기화 (모듈 전역 변수 설정) ──────────
    print("\nJira 설정 초기화 중...")
    _current_user_account_id = get_current_user_account_id()
    _sp_field_id = detect_sp_field_id()

    if _current_user_account_id:
        print(f"  담당자: {JIRA_EMAIL} ({_current_user_account_id})")
    else:
        print(f"  담당자: ⚠️  조회 실패 - 미지정으로 생성")
    print(f"  SP 필드: {_sp_field_id}")

    try:
        issue_data = load_json(file_path)
        if not isinstance(issue_data, list):
            issue_data = [issue_data]
        process_issues(issue_data)
    except Exception as e:
        print(f"실행 오류: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
