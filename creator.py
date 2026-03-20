"""
[DEPRECATED] creator.py - 기본 Jira 업로드 스크립트

이 스크립트는 계층 링크(Epic Link, issueLink) 없이 이슈만 단순 생성합니다.
Epic→Story→Task 자동 링크가 포함된 advanced-creator.py 사용을 권장합니다.

    python advanced-creator.py
"""

import warnings
import requests
import json
import os
import sys
from dotenv import load_dotenv

warnings.warn(
    "creator.py는 deprecated입니다. advanced-creator.py를 사용하세요.",
    DeprecationWarning,
    stacklevel=2,
)

# .env 파일 로드
load_dotenv()

# Jira 접근을 위한 기본 인증 정보 설정 (.env 파일 참조)
JIRA_DOMAIN = os.getenv("JIRA_DOMAIN")
JIRA_EMAIL = os.getenv("JIRA_EMAIL")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")

# 대상 스페이스(프로젝트) 키 고정 등록
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY")

if not all([JIRA_DOMAIN, JIRA_EMAIL, JIRA_API_TOKEN, JIRA_PROJECT_KEY]):
    print("경고: .env 파일에 필요한 환경 변수가 누락되었습니다.")


def load_json(filepath: str):
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)

def create_issue_in_jira(issue_data: dict):
    """
    LLM 등이 생성한 JSON 데이터(단일 이슈)를 바탕으로 Jira에 실제로 이슈를 생성합니다.
    """
    # JSON 데이터 구조체 안에 'project' 정보가 없다면 파이썬 스크립트에서 자동 주입
    if "fields" not in issue_data:
        issue_data["fields"] = {}
    
    if "project" not in issue_data["fields"]:
        issue_data["fields"]["project"] = {"key": JIRA_PROJECT_KEY}

    url = f"https://{JIRA_DOMAIN}/rest/api/2/issue"
    auth = (JIRA_EMAIL, JIRA_API_TOKEN)
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(
            url,
            data=json.dumps(issue_data),
            headers=headers,
            auth=auth
        )
        
        if response.status_code == 201:
            print(f"[성공] Jira 이슈 생성됨! ({issue_data['fields'].get('summary', '제목없음')})")
            return response.json()
        elif response.status_code == 400:
            print(f"[실패] 잘못된 필드값 ({response.status_code}): {response.text}")
        else:
            print(f"[실패] Jira 이슈 생성 에러. 상태 코드: {response.status_code}")
            print(f"응답 상세 내용: {response.text}")
            return None
            
    except Exception as e:
        print(f"요청 중 에러 발생: {e}")
        return None

if __name__ == "__main__":
    target_file = os.path.join("data", "data.json")
    
    base_dir = os.path.dirname(__file__)
    file_path = os.path.join(base_dir, target_file)
    
    if not os.path.exists(file_path):
        print(f"파일을 찾을 수 없습니다: {file_path}")
        sys.exit(1)

    print(f"1. [{os.path.basename(file_path)}] 파일에서 Jira 형식의 데이터를 읽어옵니다...")
    print(f"2. 기본 타겟 스페이스: {JIRA_PROJECT_KEY}")
    
    try:
        issue_data = load_json(file_path)
        print("3. 데이터 로드 완료. Jira 서버로 요청을 전송합니다...\n")
        
        # 데이터가 리스트(여러 개의 이슈)인지 딕셔너리(하나의 이슈)인지 판별
        if isinstance(issue_data, list):
            for idx, item in enumerate(issue_data, 1):
                print(f"--- 이슈 #{idx} 생성 시도 ---")
                result = create_issue_in_jira(item)
                if result:
                    print(f"👉 생성된 이슈 Key: {result.get('key')}\n")
        else:
            # 단일 이슈 처리
            result = create_issue_in_jira(issue_data)
            if result:
                print(f"👉 생성된 이슈 Key: {result.get('key')}")
            
    except Exception as e:
        print(f"실행 중 에러가 발생했습니다: {e}")
