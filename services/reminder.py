"""
리마인더 서비스
- APScheduler DateTrigger 로 일회성 알림 등록
- data/reminders.json 에 영속 저장 (재시작 시 복원)
- Discord 채널로 알림 전송 (bot + event loop 주입)
- user_config.REMINDER_SYNC_TO_GOOGLE_CALENDAR = True 시
  Google Calendar(primary) 에도 이벤트를 동시에 생성/삭제
"""

import asyncio
import json
import logging
import os
import uuid
from datetime import datetime

import pytz
from apscheduler.triggers.date import DateTrigger

import configs
import user_config
from integrations.google import calendar_api
from integrations.google.auth import get_credentials

logger = logging.getLogger(__name__)

_STATE_FILE = "data/reminders.json"

_scheduler = None
_bot = None
_loop = None
_reminders: dict[str, dict] = {}  # id → {id, dt, message, channel_id, gcal_event_id?}


# ── 초기화 ──────────────────────────────────────────────────────────────────

def init(scheduler) -> None:
    """main.py 에서 BackgroundScheduler 생성 직후 호출"""
    global _scheduler
    _scheduler = scheduler


def set_discord(bot, loop) -> None:
    """Discord 봇 on_ready 이후 호출 — 여기서 저장된 리마인더를 복원"""
    global _bot, _loop
    _bot = bot
    _loop = loop
    _load_and_reschedule()


# ── 공개 API ─────────────────────────────────────────────────────────────────

def add(dt: datetime, message: str, channel_id: int) -> dict:
    """
    리마인더 등록.
    REMINDER_SYNC_TO_GOOGLE_CALENDAR = True 면 Google Calendar 에도 이벤트 생성.
    등록된 reminder dict 반환.
    """
    rid = str(uuid.uuid4())[:8]
    reminder = {
        "id": rid,
        "dt": dt.isoformat(),
        "message": message,
        "channel_id": channel_id,
    }

    # Google Calendar 동기화 (옵션)
    if user_config.REMINDER_SYNC_TO_GOOGLE_CALENDAR:
        gcal_id = _gcal_create(message, dt)
        if gcal_id:
            reminder["gcal_event_id"] = gcal_id

    _reminders[rid] = reminder
    _schedule(reminder, dt)
    _save()
    logger.info("리마인더 등록: [%s] %s → %s", rid, dt.strftime("%m/%d %H:%M"), message)
    return reminder


def list_all() -> list[dict]:
    """아직 발화되지 않은 리마인더를 시간순으로 반환"""
    kst = pytz.timezone(configs.TIMEZONE)
    now = datetime.now(kst)
    active = [
        r for r in _reminders.values()
        if datetime.fromisoformat(r["dt"]) > now
    ]
    return sorted(active, key=lambda r: r["dt"])


def cancel(rid: str) -> bool:
    """
    ID 로 리마인더 취소.
    REMINDER_SYNC_TO_GOOGLE_CALENDAR = True 면 Google Calendar 이벤트도 삭제.
    성공 여부 반환.
    """
    if rid not in _reminders:
        return False

    reminder = _reminders[rid]

    # APScheduler job 제거
    try:
        _scheduler.remove_job(f"rem_{rid}")
    except Exception:
        pass

    # Google Calendar 이벤트 삭제 (옵션)
    if user_config.REMINDER_SYNC_TO_GOOGLE_CALENDAR:
        gcal_id = reminder.get("gcal_event_id")
        if gcal_id:
            _gcal_delete(gcal_id)

    del _reminders[rid]
    _save()
    logger.info("리마인더 취소: [%s]", rid)
    return True


def cancel_by_desc(description: str) -> list[str]:
    """description 키워드가 포함된 리마인더 모두 취소. 취소된 id 목록 반환"""
    matched = [r for r in list_all() if description in r["message"]]
    return [r["id"] for r in matched if cancel(r["id"])]


# ── 내부 헬퍼 ────────────────────────────────────────────────────────────────

def _schedule(reminder: dict, dt: datetime) -> None:
    _scheduler.add_job(
        _fire,
        DateTrigger(run_date=dt),
        id=f"rem_{reminder['id']}",
        args=[reminder["id"]],
        misfire_grace_time=300,
        replace_existing=True,
    )


def _fire(rid: str) -> None:
    """APScheduler 백그라운드 스레드에서 호출됨"""
    reminder = _reminders.pop(rid, None)
    if not reminder:
        return
    _save()
    if _bot and _loop:
        asyncio.run_coroutine_threadsafe(_send(reminder), _loop)
    logger.info("리마인더 발화: [%s] %s", rid, reminder["message"])


async def _send(reminder: dict) -> None:
    ch = _bot.get_channel(reminder["channel_id"])
    if ch:
        await ch.send(f"⏰  {reminder['message']}")


def _gcal_create(message: str, dt: datetime) -> str | None:
    """Google Calendar 에 이벤트 생성. 실패 시 None 반환 (리마인더 자체는 등록 유지)"""
    try:
        creds = get_credentials(configs.GOOGLE_CREDENTIALS_PATH, configs.GOOGLE_TOKEN_PATH)
        service = calendar_api.get_service(creds)
        return calendar_api.create_event(service, f"⏰ {message}", dt)
    except Exception as e:
        logger.warning("Google Calendar 이벤트 생성 실패 (Discord 알림은 정상 등록됨): %s", e)
        return None


def _gcal_delete(gcal_event_id: str) -> None:
    """Google Calendar 이벤트 삭제. 실패해도 로컬 취소는 진행"""
    try:
        creds = get_credentials(configs.GOOGLE_CREDENTIALS_PATH, configs.GOOGLE_TOKEN_PATH)
        service = calendar_api.get_service(creds)
        calendar_api.delete_event(service, gcal_event_id)
    except Exception as e:
        logger.warning("Google Calendar 이벤트 삭제 실패: %s", e)


def _load_and_reschedule() -> None:
    global _reminders
    if not os.path.exists(_STATE_FILE):
        return
    try:
        with open(_STATE_FILE, encoding="utf-8") as f:
            data: dict = json.load(f)

        kst = pytz.timezone(configs.TIMEZONE)
        now = datetime.now(kst)
        _reminders = {}
        skipped = 0

        for rid, r in data.items():
            dt = datetime.fromisoformat(r["dt"])
            if dt > now:
                _reminders[rid] = r
                _schedule(r, dt)
            else:
                skipped += 1

        logger.info("리마인더 복원 완료: %d건 활성 / %d건 만료 제거", len(_reminders), skipped)
    except Exception as e:
        logger.error("리마인더 복원 실패: %s", e)


def _save() -> None:
    os.makedirs("data", exist_ok=True)
    with open(_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(_reminders, f, ensure_ascii=False, indent=2)
