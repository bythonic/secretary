"""
Google OAuth2 초기 인증 스크립트
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Docker 실행 전, 로컬에서 딱 한 번만 실행하세요.

  python setup_auth.py

브라우저가 열리면 Google 계정으로 로그인 → 허용을 누르면
token.json 이 생성됩니다. 이후 Docker가 이 파일을 마운트해 사용합니다.
"""

import os
import sys

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    # 캘린더 읽기 + 쓰기 권한 (리마인더 → Google Calendar 동기화 기능에 필요)
    "https://www.googleapis.com/auth/calendar",
]

CREDENTIALS_PATH = os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json")
TOKEN_PATH = os.getenv("GOOGLE_TOKEN_PATH", "token.json")


def main():
    if not os.path.exists(CREDENTIALS_PATH):
        print(f"\n❌  {CREDENTIALS_PATH} 파일을 찾을 수 없습니다.")
        print("─" * 60)
        print("Google Cloud Console 에서 OAuth2 자격증명을 만드세요:")
        print("  1. https://console.cloud.google.com 접속")
        print("  2. 새 프로젝트 생성")
        print("  3. API 및 서비스 → 라이브러리")
        print("     → Gmail API 활성화")
        print("     → Google Calendar API 활성화")
        print("  4. OAuth 동의 화면 → 외부 → 테스트 사용자에 본인 Gmail 추가")
        print("  5. 사용자 인증 정보 → OAuth 2.0 클라이언트 ID")
        print("     → 애플리케이션 유형: 데스크톱 앱")
        print("     → JSON 다운로드 → credentials.json 으로 저장")
        print("─" * 60)
        sys.exit(1)

    creds = None

    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    if creds and creds.valid:
        print(f"✅  이미 유효한 토큰이 있습니다: {TOKEN_PATH}")
        return

    if creds and creds.expired and creds.refresh_token:
        print("🔄  토큰 갱신 중...")
        creds.refresh(Request())
    else:
        print("🌐  브라우저에서 Google 계정 인증을 진행합니다...")
        flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
        creds = flow.run_local_server(port=0)

    with open(TOKEN_PATH, "w") as f:
        f.write(creds.to_json())

    print(f"\n✅  인증 완료! 토큰 저장됨: {TOKEN_PATH}")
    print("이제 Docker Compose 를 실행할 수 있습니다.")
    print("  docker compose up -d --build")


if __name__ == "__main__":
    main()
