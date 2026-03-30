import logging
from datetime import datetime

import pytz

import configs
from integrations.discord.webhook import send_embeds
from integrations.google import calendar_api
from integrations.google.auth import get_credentials
from services._calendar_format import format_event_line

logger = logging.getLogger(__name__)


def run():
    """오늘의 전체 일정 Discord 전송"""
    try:
        creds = get_credentials(configs.GOOGLE_CREDENTIALS_PATH, configs.GOOGLE_TOKEN_PATH)
        service = calendar_api.get_service(creds)
        events = calendar_api.get_today_events(service, configs.TIMEZONE)
        _send_daily_schedule(events)
    except Exception as e:
        logger.error("전체 일정 오류: %s", e)


def _send_daily_schedule(events: list[dict]) -> None:
    kst = pytz.timezone(configs.TIMEZONE)
    mine, company = [], []

    for ev in events:
        line = format_event_line(ev, kst)
        if ev.get("is_mine"):
            mine.append(line)
        else:
            company.append(line)

    fields = []
    if mine:
        fields.append({"name": "👤 내 일정", "value": "\n".join(mine), "inline": False})
    if company:
        fields.append({"name": "🏢 회사 일정", "value": "\n".join(company), "inline": False})
    if not fields:
        fields.append({"name": "\u200b", "value": "오늘은 등록된 일정이 없습니다.", "inline": False})

    date_str = datetime.now(kst).strftime("%Y년 %m월 %d일")
    embed = {
        "title": f"🗓️ 전체 일정  ·  {date_str}",
        "color": 0x4285F4,
        "fields": fields,
        "footer": {"text": "from Google Calendar"},
    }
    send_embeds(configs.DISCORD_WEBHOOK_CALENDAR, [embed])
    logger.info("전체 일정 전송: %d건", len(events))


