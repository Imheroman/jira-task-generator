# Jira API 자동화 도구

이 폴더는 Jira에 이슈(Story, Epic, Task 등)를 자동으로 생성하는 도구가 모여있는 곳입니다.

## 파일 구성 및 용도

*   `template.json`: **참고용 가이드 문서**입니다. 다른 LLM 모델이 Jira 이슈 생성을 위한 데이터를 만들 때, 이 파일에 정의된 JSON 구조(규격)를 따르도록 지시하는 프롬프트 역할을 합니다.
*   `data.json`: LLM을 통해 생성된 **최종 결과물(데이터)**이 들어가는 파일입니다. LLM이 `template.json`의 구조에 맞춰 내용을 채워주면, 그 결과가 이 파일에 저장됩니다.
*   `creator.py`: `data.json`의 내용을 읽어서 **실제로 Jira 서버에 API 요청을 보내고 이슈를 생성**하는 파이썬 실행 스크립트입니다.

## 사용 방법

### 1. 가상 환경 및 패키지 설치 (필수)
이 폴더의 스크립트는 메인 AI 서버(`ai`)와는 **별도의 프로젝트**로 동작하며 `requests` 패키지를 단독으로 사용합니다.

1. 실행 전 파이썬 가상 환경을 활성화합니다.
2. 이 폴더 내의 전용 패키지를 설치합니다.

```bash
cd jira
pip install -r requirements.txt
```

### 2. 설정
실제 Jira에 이슈를 생성하기 위해 인증 정보가 필요합니다. `jira` 폴더에 있는 `.env.example` 파일의 이름을 `.env`로 변경(또는 복사본 생성)한 뒤, 다음 본인의 값을 채워주세요. (보안상 `.env` 파일은 Git에 업로드되지 않습니다)

```env
JIRA_DOMAIN=여러분의지라도메인.atlassian.net
JIRA_EMAIL=Jira가입이메일
JIRA_API_TOKEN=Jira_API_토큰
JIRA_PROJECT_KEY=스페이스이름(KEY)
```

#### Jira API 토큰 생성 방법

제 [노션](https://www.notion.so/28-dd/Jira-API-Token-31ebdf13d4028040862be11afe3b1e54?source=copy_link)을 참고해주세요

### 3. 데이터 준비
`template.json` 양식에 맞춘 JSON 문자열을 생성받고, 이를 `data.json` 파일에 저장합니다.

```json
{
  "fields": {
    "summary": "추가할 이슈 제목",
    "description": "이슈 상세 설명",
    "issuetype": {
      "name": "Story"
    },
    ...
  }
}
```

### 4. 실제 이슈 생성 (파이썬 스크립트 실행)
`data.json`의 내용을 바탕으로 Jira에 즉시 이슈를 생성하려면 현재 폴더(`ai`)에서 아래 명령어를 실행합니다.
```bash
python creator.py
```
실행 결과 터미널에 _"성공적으로 Jira 이슈가 생성되었습니다!"_ 메시지가 뜨면 Jira 웹포털에서 정상적으로 이슈가 확인됩니다.
