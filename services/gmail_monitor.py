import json
import logging
import os

import configs
from integrations.discord.webhook import send_embeds
from integrations.google import gmail as gmail_api
from integrations.google.auth import get_credentials

logger = logging.getLogger(__name__)

_STATE_FILE = "data/gmail_state.json"


def run():
    """새 이메일 확인 후 Discord 알림"""
    try:
        creds = get_credentials(configs.GOOGLE_CREDENTIALS_PATH, configs.GOOGLE_TOKEN_PATH)
        service = gmail_api.get_service(creds)

        state = _load_state()
        emails, new_history_id = gmail_api.fetch_new_emails(service, state.get("last_history_id"))

        for email in emails:
            _notify(email)

        _save_state({"last_history_id": new_history_id})

        if emails:
            logger.info("새 이메일 알림 %d건 전송", len(emails))

    except Exception as e:
        logger.error("Gmail 모니터 오류: %s", e)


def _notify(email: dict) -> None:
    sender = email["sender"]
    subject = email["subject"]
    snippet = (email["snippet"] or "") + "..."
    date_str = _format_date(email.get("date", ""))
    mail_url = f"https://mail.google.com/mail/u/0/#inbox/{email['id']}"

    embed = {
        "title": f"📧  {subject[:200]}",
        "description": snippet,
        "color": 0x4285F4,
        "fields": [
            {"name": "보낸 사람", "value": sender[:100], "inline": True},
            {"name": "날짜", "value": date_str, "inline": True},
            {"name": "\u200b", "value": f"[📬 메일 확인하기]({mail_url})", "inline": False},
        ],
    }
    send_embeds(configs.DISCORD_WEBHOOK_GMAIL, [embed])


def _format_date(raw: str) -> str:
    """'Tue, 17 Mar 2026 16:33:29 +0900' → '26-03-17 16:33'"""
    import re
    from email.utils import parsedate
    try:
        t = parsedate(raw)
        if t:
            return f"{str(t[0])[2:]}-{t[1]:02d}-{t[2]:02d} {t[3]:02d}:{t[4]:02d}"
    except Exception:
        pass
    # 파싱 실패 시 숫자만 추출해서 대충 맞춤
    nums = re.findall(r"\d+", raw)
    if len(nums) >= 5:
        return f"{nums[2][2:]}-{nums[1]}-{nums[0]} {nums[3]}:{nums[4]}"
    return raw[:16] if raw else "-"


def _load_state() -> dict:
    if os.path.exists(_STATE_FILE):
        with open(_STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_state(state: dict) -> None:
    os.makedirs("data", exist_ok=True)
    with open(_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f)
