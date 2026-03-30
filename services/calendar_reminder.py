import json
import logging
import os
from datetime import datetime

import pytz

import configs
from integrations.discord.webhook import send_embeds
from integrations.google import calendar_api
from integrations.google.auth import get_credentials
from services._calendar_format import format_event_line

logger = logging.getLogger(__name__)

_STATE_FILE = "data/calendar_state.json"

# 리마인더 상태: {event_id: ["30min", "5min"]}
_notified: dict[str, list[str]] = {}
# 새 일정 감지용 sync token
_sync_token: str = ""


def run():
    """캘린더 확인: 새 일정 감지 + 30분/5분 전 리마인더"""
    _load_state()
    try:
        creds = get_credentials(configs.GOOGLE_CREDENTIALS_PATH, configs.GOOGLE_TOKEN_PATH)
        service = calendar_api.get_service(creds)

        _check_new_events(service)
        _check_reminders(service)

    except Exception as e:
        logger.error("캘린더 오류: %s", e)


# ── 새 일정 감지 ────────────────────────────────────────────────


def _check_new_events(service) -> None:
    global _sync_token

    events, new_token = calendar_api.get_calendar_changes(service, _sync_token or None, configs.TIMEZONE)

    # 최초 초기화 시엔 알림 없이 토큰만 저장
    if not _sync_token:
        _sync_token = new_token
        _save_state()
        return

    if new_token == _sync_token:
        return

    _sync_token = new_token
    _save_state()

    if events:
        _send_new_schedule(events)


def _send_new_schedule(events: list[dict]) -> None:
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
        return

    now_str = datetime.now(kst).strftime("%y.%m.%d %p %I:%M").replace("AM", "오전").replace("PM", "오후")
    embed = {
        "title": "🗓️ 새 일정",
        "color": 0x4285F4,
        "fields": fields,
        "footer": {"text": f"from Google Calendar · {now_str}"},
    }
    send_embeds(configs.DISCORD_WEBHOOK_CALENDAR, [embed])
    logger.info("새 일정 알림 전송: %d건", len(events))



# ── 30분/5분 전 리마인더 ────────────────────────────────────────


def _check_reminders(service) -> None:
    events = calendar_api.get_upcoming_events(service, configs.TIMEZONE, hours_ahead=2)
    kst = pytz.timezone(configs.TIMEZONE)
    now = datetime.now(kst)

    for event in events:
        if event["all_day"]:
            continue

        start_dt = _parse_dt(event["start"], kst)
        if start_dt is None:
            continue

        minutes_until = (start_dt - now).total_seconds() / 60
        eid = event["id"]

        if 28 <= minutes_until <= 33:
            if "30min" not in _notified.get(eid, []):
                _send_reminder(event, start_dt, kst, label="30분 전", color=0xFF9800)
                _notified.setdefault(eid, []).append("30min")
                _save_state()

        elif 3 <= minutes_until <= 8:
            if "5min" not in _notified.get(eid, []):
                _send_reminder(event, start_dt, kst, label="5분 전 ⚡", color=0xF44336)
                _notified.setdefault(eid, []).append("5min")
                _save_state()

    _cleanup(events)


def _send_reminder(event: dict, start_dt: datetime, kst, label: str, color: int) -> None:
    time_str = start_dt.astimezone(kst).strftime("%H:%M")
    link = event.get("html_link", "")

    # 시간 | 제목 | 장소 형식
    parts = [time_str, event["title"]]
    if event.get("location"):
        parts.append(event["location"])
    desc_line = " | ".join(parts)

    fields = []
    if event.get("description"):
        fields.append({"name": "📝 메모", "value": event["description"][:500], "inline": False})

    embed = {
        "title": f"🔔 리마인더  ·  {label}",
        "description": desc_line,
        "color": color,
        "fields": fields,
        "footer": {"text": "Google Calendar 리마인더"},
    }
    if link:
        embed["url"] = link
    send_embeds(configs.DISCORD_WEBHOOK_CALENDAR, [embed])
    logger.info("캘린더 알림 전송: %s (%s)", event["title"], label)


# ── 유틸 ───────────────────────────────────────────────────────


def _parse_dt(raw: str, kst) -> datetime | None:
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = kst.localize(dt)
        return dt
    except Exception:
        return None


def _cleanup(current_events: list[dict]) -> None:
    current_ids = {e["id"] for e in current_events}
    to_remove = [eid for eid in _notified if eid not in current_ids]
    for eid in to_remove:
        del _notified[eid]
    if to_remove:
        _save_state()


def _load_state() -> None:
    global _notified, _sync_token
    if os.path.exists(_STATE_FILE):
        with open(_STATE_FILE, encoding="utf-8") as f:
            data = json.load(f)
            # 이전 버전 호환: dict 형태로 저장됐던 경우
            if isinstance(data, dict) and "sync_token" in data:
                _notified = data.get("notified", {})
                _sync_token = data.get("sync_token", "")
            else:
                _notified = data  # 이전 포맷


def _save_state() -> None:
    os.makedirs("data", exist_ok=True)
    with open(_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"notified": _notified, "sync_token": _sync_token}, f)
