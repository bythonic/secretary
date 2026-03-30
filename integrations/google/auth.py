import logging
import os

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    # calendar.readonly 대신 calendar 전체 권한을 요청합니다.
    # REMINDER_SYNC_TO_GOOGLE_CALENDAR = True 일 때 이벤트 생성/삭제에 필요합니다.
    # False 일 때도 읽기는 정상 동작하므로 항상 이 스코프를 사용합니다.
    "https://www.googleapis.com/auth/calendar",
]


def get_credentials(credentials_path: str, token_path: str) -> Credentials:
    """저장된 토큰 로드 및 자동 갱신. 토큰 없으면 RuntimeError."""
    creds = None

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        logger.info("Google 액세스 토큰 갱신 중...")
        creds.refresh(Request())
        _save_token(creds, token_path)
        return creds

    raise RuntimeError(
        f"유효한 인증 토큰이 없습니다.\n"
        f"컨테이너 밖에서 먼저 'python setup_auth.py' 를 실행하세요."
    )


def _save_token(creds: Credentials, token_path: str) -> None:
    with open(token_path, "w") as f:
        f.write(creds.to_json())
    logger.info("토큰 저장 완료: %s", token_path)
