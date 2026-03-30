import os
from dotenv import load_dotenv

load_dotenv()

# ── Gemini AI ───────────────────────────────────────────────────────────
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

# ── Discord 웹훅 URL ────────────────────────────────────────────────────
DISCORD_WEBHOOK_MORNING: str = os.getenv("DISCORD_WEBHOOK_MORNING", "")
DISCORD_WEBHOOK_GMAIL: str = os.getenv("DISCORD_WEBHOOK_GMAIL", "")
DISCORD_WEBHOOK_CALENDAR: str = os.getenv("DISCORD_WEBHOOK_CALENDAR", "")

# ── Google OAuth2 인증 파일 경로 ────────────────────────────────────────
GOOGLE_CREDENTIALS_PATH: str = os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json")
GOOGLE_TOKEN_PATH: str = os.getenv("GOOGLE_TOKEN_PATH", "token.json")

# ── Discord 봇 ──────────────────────────────────────────────────────────
DISCORD_BOT_TOKEN: str = os.getenv("DISCORD_BOT_TOKEN", "")
DISCORD_ASSISTANT_CHANNEL_ID: str = os.getenv("DISCORD_ASSISTANT_CHANNEL_ID", "")

# ── KakaoTalk 나에게 보내기 ─────────────────────────────────────────────
KAKAO_REST_API_KEY: str = os.getenv("KAKAO_REST_API_KEY", "")
KAKAO_CLIENT_SECRET: str = os.getenv("KAKAO_CLIENT_SECRET", "")
KAKAO_REFRESH_TOKEN: str = os.getenv("KAKAO_REFRESH_TOKEN", "")

# ── 공통 ────────────────────────────────────────────────────────────────
TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Seoul")
