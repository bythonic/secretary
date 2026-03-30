import logging
from datetime import datetime

import pytz
from google import genai
from google.genai import types

import configs
from integrations.google import calendar_api
from integrations.google import gmail as gmail_api
from integrations.google.auth import get_credentials

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
당신은 사용자의 개인 AI 비서입니다.
아래에 제공된 사용자의 실제 Gmail과 Google Calendar 데이터를 참고하여 질문에 답변하세요.

현재 시각: {now}

━━━ 📧 Gmail (최근 중요 메일) ━━━
{gmail_context}

━━━ 🗓️ Google Calendar (향후 7일 일정) ━━━
{calendar_context}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

지침:
- 위 데이터에 있는 내용은 정확하게 인용하세요.
- 데이터에 없는 내용은 솔직하게 없다고 말하되, 일반적인 질문은 인터넷 검색을 활용해 답변하세요.
- 답변은 항상 한국어로, 친절하고 간결하게 작성하세요.
- Discord 메시지 형식에 맞게 마크다운을 활용하세요 (**굵게**, `코드`, > 인용 등).
"""


def ask(question: str, history: list[dict]) -> tuple[str, list[dict]]:
    """
    Gmail + Calendar 컨텍스트 + 대화 히스토리를 포함해 Gemini에게 질문.
    Returns: (answer, updated_history)
    history 형식: [{"role": "user"|"model", "parts": [{"text": "..."}]}, ...]
    """
    try:
        creds = get_credentials(configs.GOOGLE_CREDENTIALS_PATH, configs.GOOGLE_TOKEN_PATH)
        kst = pytz.timezone(configs.TIMEZONE)
        now = datetime.now(kst)

        gmail_context = _build_gmail_context(creds)
        calendar_context = _build_calendar_context(creds, now, kst)

        system_prompt = _SYSTEM_PROMPT.format(
            now=now.strftime("%Y년 %m월 %d일 (%A) %H:%M"),
            gmail_context=gmail_context,
            calendar_context=calendar_context,
        )

        # 히스토리 + 현재 질문을 contents 로 구성
        contents = list(history) + [{"role": "user", "parts": [{"text": question}]}]

        client = genai.Client(api_key=configs.GEMINI_API_KEY)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=1.0,
            ),
        )
        answer = response.text

        # 히스토리 업데이트
        updated = contents + [{"role": "model", "parts": [{"text": answer}]}]
        return answer, updated

    except Exception as e:
        logger.error("Gemini 질문 처리 실패: %s", e)
        return f"⚠️ 오류가 발생했습니다: {e}", history


def _build_gmail_context(creds) -> str:
    try:
        service = gmail_api.get_service(creds)
        result = (
            service.users()
            .messages()
            .list(
                userId="me",
                q="is:unread -category:promotions -category:social -from:github.com -from:noreply",
                maxResults=15,
            )
            .execute()
        )

        lines = []
        for meta in result.get("messages", [])[:10]:
            msg = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=meta["id"],
                    format="metadata",
                    metadataHeaders=["Subject", "From", "Date"],
                )
                .execute()
            )
            h = {item["name"]: item["value"] for item in msg["payload"]["headers"]}
            snippet = msg.get("snippet", "")[:120]
            lines.append(
                f"• [{h.get('Date', '')[:16]}] {h.get('From', '')} | {h.get('Subject', '')} | {snippet}"
            )

        return "\n".join(lines) if lines else "최근 중요 메일 없음"

    except Exception as e:
        logger.warning("Gmail 컨텍스트 조회 실패: %s", e)
        return f"Gmail 조회 실패: {e}"


def _build_calendar_context(creds, now: datetime, kst) -> str:
    try:
        service = calendar_api.get_service(creds)
        events = calendar_api.get_upcoming_events(service, configs.TIMEZONE, hours_ahead=24 * 7)

        if not events:
            return "향후 7일 내 등록된 일정 없음"

        lines = []
        for ev in events:
            if ev["all_day"]:
                time_str = ev["start"]
            else:
                try:
                    dt = datetime.fromisoformat(ev["start"])
                    if dt.tzinfo is None:
                        dt = kst.localize(dt)
                    time_str = dt.astimezone(kst).strftime("%m/%d(%a) %H:%M")
                except Exception:
                    time_str = ev["start"]

            loc = f" | 📍{ev['location']}" if ev.get("location") else ""
            lines.append(f"• {time_str} | {ev['title']}{loc}")

        return "\n".join(lines)

    except Exception as e:
        logger.warning("캘린더 컨텍스트 조회 실패: %s", e)
        return f"캘린더 조회 실패: {e}"
