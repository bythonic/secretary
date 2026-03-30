"""
Gemini 를 이용한 리마인더 인텐트 파싱

반환 형식 (dict):
  {"action": "create",       "dt": "<ISO8601+09:00>", "message": "..."}
  {"action": "list"}
  {"action": "cancel",       "id": "<8자리 ID>"}
  {"action": "cancel_desc",  "description": "키워드"}
  {"action": "none"}
"""

import json
import logging
import re
from datetime import datetime

import pytz
from google import genai
from google.genai import types

import configs

logger = logging.getLogger(__name__)

_PROMPT = """\
현재 시각: {now}

사용자 메시지: "{message}"

위 메시지가 리마인더(알림/알람) 관련 요청인지 판단하고, 아래 JSON 형식 중 하나로만 응답하세요.
리마인더와 무관한 일반 질문이면 반드시 {{"action":"none"}} 만 반환하세요.
JSON 외의 텍스트(설명, 마크다운 코드블록 등)는 절대 포함하지 마세요.

── 리마인더 등록 ──
{{"action":"create","dt":"YYYY-MM-DDTHH:MM:SS+09:00","message":"알림 메시지"}}

── 리마인더 목록 조회 ──
{{"action":"list"}}

── ID 로 취소 ──
{{"action":"cancel","id":"8자리ID"}}

── 내용 키워드로 취소 ──
{{"action":"cancel_desc","description":"키워드"}}

규칙:
- dt 는 반드시 현재 시각({now}) 이후의 KST(+09:00) ISO8601 datetime 이어야 합니다.
- "내일", "다음 주", "이번 주 금요일" 같은 상대적 표현은 현재 시각을 기준으로 절대 datetime 으로 변환하세요.
- 시각이 명시되지 않으면 해당 날짜의 09:00:00 으로 가정하세요.
- message 는 사용자가 원하는 알림 내용을 자연스러운 한국어 문장으로 작성하세요.

예시 (현재 시각이 2026-03-23 11:00 이라고 가정):
- "내일 오후 2시에 우산 챙기라고 알려줘"      → {{"action":"create","dt":"2026-03-24T14:00:00+09:00","message":"우산 챙기세요!"}}
- "매주 월요일 회의 준비 알려줘"              → {{"action":"create","dt":"2026-03-30T09:00:00+09:00","message":"회의 준비하세요!"}}
- "등록된 알림 목록 보여줘"                   → {{"action":"list"}}
- "우산 알림 취소해줘"                        → {{"action":"cancel_desc","description":"우산"}}
- "abc12345 리마인더 취소해줘"                → {{"action":"cancel","id":"abc12345"}}
- "오늘 날씨 어때?"                           → {{"action":"none"}}
- "내 일정 알려줘"                            → {{"action":"none"}}
"""


def parse(message: str) -> dict:
    """사용자 메시지에서 리마인더 인텐트 추출. 실패 시 {"action":"none"} 반환"""
    try:
        kst = pytz.timezone(configs.TIMEZONE)
        now_str = datetime.now(kst).strftime("%Y-%m-%d %H:%M (%A)")

        client = genai.Client(api_key=configs.GEMINI_API_KEY)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=_PROMPT.format(now=now_str, message=message),
            config=types.GenerateContentConfig(temperature=0),
        )

        raw = response.text.strip()
        raw = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()
        result = json.loads(raw)

        action = result.get("action", "none")
        if action not in ("create", "list", "cancel", "cancel_desc", "none"):
            return {"action": "none"}

        return result

    except Exception as e:
        logger.warning("리마인더 인텐트 파싱 실패: %s", e)
        return {"action": "none"}
