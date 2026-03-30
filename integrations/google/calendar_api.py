import logging
from datetime import datetime, timedelta
from typing import Optional

import pytz
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)


def get_service(creds: Credentials):
    return build("calendar", "v3", credentials=creds)


def _get_all_calendar_ids(service) -> list[str]:
    """접근 가능한 모든 캘린더 ID 반환"""
    try:
        result = service.calendarList().list().execute()
        return [item["id"] for item in result.get("items", [])]
    except Exception as e:
        logger.warning("캘린더 목록 조회 실패, primary만 사용: %s", e)
        return ["primary"]


def get_upcoming_events(service, timezone: str, hours_ahead: int = 2) -> list[dict]:
    """현재 시각부터 hours_ahead 시간 이내 이벤트 반환 (모든 캘린더)"""
    try:
        tz = pytz.timezone(timezone)
        now = datetime.now(tz)
        time_max = now + timedelta(hours=hours_ahead)

        calendar_ids = _get_all_calendar_ids(service)
        seen_ids = set()
        events = []

        for cal_id in calendar_ids:
            try:
                result = (
                    service.events()
                    .list(
                        calendarId=cal_id,
                        timeMin=now.isoformat(),
                        timeMax=time_max.isoformat(),
                        singleEvents=True,
                        orderBy="startTime",
                    )
                    .execute()
                )
                for item in result.get("items", []):
                    if item["id"] not in seen_ids:
                        seen_ids.add(item["id"])
                        events.append(_parse_item(item))
            except Exception as e:
                logger.warning("캘린더 %s 조회 실패: %s", cal_id, e)

        events.sort(key=lambda ev: ev["start"])
        return events

    except Exception as e:
        logger.error("캘린더 이벤트 조회 오류: %s", e)
        return []


def get_today_events(service, timezone: str) -> list[dict]:
    """오늘 하루(자정~자정) 전체 이벤트 반환 (모든 캘린더)"""
    try:
        tz = pytz.timezone(timezone)
        now = datetime.now(tz)
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)

        calendar_ids = _get_all_calendar_ids(service)
        seen_ids = set()
        events = []

        for cal_id in calendar_ids:
            try:
                result = (
                    service.events()
                    .list(
                        calendarId=cal_id,
                        timeMin=day_start.isoformat(),
                        timeMax=day_end.isoformat(),
                        singleEvents=True,
                        orderBy="startTime",
                    )
                    .execute()
                )
                for item in result.get("items", []):
                    if item["id"] not in seen_ids:
                        seen_ids.add(item["id"])
                        events.append(_parse_item(item))
            except Exception as e:
                logger.warning("캘린더 %s 조회 실패: %s", cal_id, e)

        events.sort(key=lambda ev: ev["start"])
        return events

    except Exception as e:
        logger.error("오늘 일정 조회 오류: %s", e)
        return []


def get_calendar_changes(
    service, sync_token: Optional[str], timezone: str
) -> tuple[list[dict], str]:
    """
    sync_token 이후 추가/변경된 이벤트 반환.
    sync_token=None 이면 현재 시각 이후 이벤트를 기준으로 초기화.
    Returns: (events, new_sync_token)
    """
    try:
        if sync_token:
            result = service.events().list(
                calendarId="primary",
                syncToken=sync_token,
                singleEvents=True,
            ).execute()
        else:
            tz = pytz.timezone(timezone)
            now = datetime.now(tz)
            result = service.events().list(
                calendarId="primary",
                timeMin=now.isoformat(),
                singleEvents=True,
                orderBy="startTime",
            ).execute()

        new_sync_token = result.get("nextSyncToken", sync_token or "")
        events = [
            _parse_item(item)
            for item in result.get("items", [])
            if item.get("status") != "cancelled"
        ]
        return events, new_sync_token

    except Exception as e:
        # 410: sync token 만료 → 재초기화 (1회만)
        if "410" in str(e) and sync_token:
            logger.warning("sync token 만료, 재초기화")
            return get_calendar_changes(service, None, timezone)
        logger.error("캘린더 변경사항 조회 오류: %s", e)
        return [], sync_token or ""


def create_event(service, title: str, dt: datetime, description: str = "") -> str:
    """
    Google Calendar(primary) 에 리마인더용 이벤트를 생성합니다.
    이벤트 시작 시각에 팝업 알림이 발생합니다.
    Returns: 생성된 이벤트 ID
    """
    end_dt = dt + timedelta(minutes=30)
    body = {
        "summary": title,
        "description": description,
        "start": {"dateTime": dt.isoformat(), "timeZone": "Asia/Seoul"},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": "Asia/Seoul"},
        "reminders": {
            "useDefault": False,
            "overrides": [{"method": "popup", "minutes": 0}],
        },
    }
    result = service.events().insert(calendarId="primary", body=body).execute()
    logger.info("Google Calendar 이벤트 생성: %s (%s)", title, result["id"])
    return result["id"]


def delete_event(service, event_id: str) -> None:
    """Google Calendar(primary) 에서 이벤트를 삭제합니다."""
    try:
        service.events().delete(calendarId="primary", eventId=event_id).execute()
        logger.info("Google Calendar 이벤트 삭제: %s", event_id)
    except Exception as e:
        logger.warning("Google Calendar 이벤트 삭제 실패 (이미 삭제됐을 수 있음): %s", e)


def _parse_item(item: dict) -> dict:
    start_raw = item["start"].get("dateTime", item["start"].get("date", ""))
    end_raw = item["end"].get("dateTime", item["end"].get("date", ""))
    all_day = "dateTime" not in item["start"]

    organizer = item.get("organizer", {})
    attendees = item.get("attendees", [])
    # organizer가 나 자신이거나, attendees 중 self=True 인 경우 → 내 일정
    is_mine = organizer.get("self", False) or any(a.get("self") for a in attendees)

    return {
        "id": item["id"],
        "title": item.get("summary", "(제목 없음)"),
        "start": start_raw,
        "end": end_raw,
        "location": item.get("location", ""),
        "description": item.get("description", ""),
        "all_day": all_day,
        "is_mine": is_mine,
        "html_link": item.get("htmlLink", ""),
    }
