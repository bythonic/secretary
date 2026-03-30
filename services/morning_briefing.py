import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

import pytz
from google import genai
from google.genai import types

import configs
from integrations.discord.webhook import error_embed, send_embeds
from integrations.kakao import messaging as kakao
from user_config import (
    BRIEFING_AI_NEWS_COUNT as AI_NEWS_COUNT,
    BRIEFING_COLOR_AI_NEWS as COLOR_AI_NEWS,
    BRIEFING_COLOR_HEADER as COLOR_HEADER,
    BRIEFING_COLOR_LIFESTYLE as COLOR_LIFESTYLE,
    BRIEFING_COLOR_STOCK_NEWS as COLOR_STOCK_NEWS,
    BRIEFING_COLOR_STOCK_PICKS as COLOR_STOCK_PICKS,
    BRIEFING_LIFESTYLE_COUNT as LIFESTYLE_COUNT,
    BRIEFING_STOCK_NEWS_COUNT as STOCK_NEWS_COUNT,
    BRIEFING_STOCK_PICKS_COUNT as STOCK_PICKS_COUNT,
    ENABLE_DISCORD,
    ENABLE_KAKAO,
    PROMPT_LIFESTYLE_FOCUS,
    PROMPT_PERSONA,
)

logger = logging.getLogger(__name__)

# ── 설정 변경은 user_config.py 에서만 하세요 ──────────────────────────

_PROMPT = """
오늘 날짜: {{date}}

당신은 {persona}을 위한 개인 비서입니다.
인터넷을 검색하여 최신 정보를 수집하고, 아래 JSON 형식으로만 응답하세요.
JSON 외 다른 텍스트(설명, 마크다운 코드블록 등)는 절대 포함하지 마세요.

{{{{
  "ai_news": [
        {{{{"title": "뉴스 제목", "summary": "2~3문장 요약", "source": "출처 매체명", "url": "원문 URL"}}}}
  ],
  "stock_news": [
        {{{{"title": "뉴스 제목", "summary": "요약", "impact": "긍정적 또는 부정적 또는 중립", "url": "원문 URL"}}}}
  ],
  "stock_picks": [
        {{{{"ticker": "종목코드", "name": "종목명", "market": "KOSPI/KOSDAQ/NASDAQ/NYSE", "reason": "추천 근거 2~3문장", "url": "참고 URL"}}}}
  ],
  "lifestyle_info": [
        {{{{"title": "정책/혜택 제목", "content": "내용", "category": "주거/금융/건강/문화/교통/기타", "url": "공식 또는 참고 URL"}}}}
  ]
}}}}

각 섹션 수집 지침:
- ai_news: 최근 24시간 AI 업계 주요 뉴스 {ai_news_count}개 (국내외)
- stock_news: 오늘 국내외 주식시장에 영향을 줄 뉴스 {stock_news_count}개
- stock_picks: 오늘 주목할 국내외 주식 {stock_picks_count}개 (상승 근거 구체적으로)
- lifestyle_info: {lifestyle_focus}에게 유용한 정책·혜택·꿀팁 {lifestyle_count}개
- 모든 항목에는 실제로 열 수 있는 전체 https URL 을 url 필드에 반드시 포함하세요
- 뉴스는 가능하면 원문 기사 URL, 생활 정보는 공식 페이지 URL 을 우선하세요

모든 내용은 한국어로 작성하세요.
""".format(
    persona=PROMPT_PERSONA,
    ai_news_count=AI_NEWS_COUNT,
    stock_news_count=STOCK_NEWS_COUNT,
    stock_picks_count=STOCK_PICKS_COUNT,
    lifestyle_focus=PROMPT_LIFESTYLE_FOCUS,
    lifestyle_count=LIFESTYLE_COUNT,
)

_IMPACT_EMOJI = {"긍정적": "📈", "부정적": "📉", "중립": "➡️"}
_CATEGORY_EMOJI = {
    "주거": "🏠", "금융": "💰", "건강": "💊",
    "문화": "🎭", "교통": "🚇", "기타": "📌",
}


def run():
    """아침 브리핑 생성 → Discord + KakaoTalk 병렬 전송"""
    kst = pytz.timezone(configs.TIMEZONE)
    now = datetime.now(kst)
    date_str = now.strftime("%Y년 %m월 %d일")

    try:
        data = _call_gemini(now)
        embeds = _build_embeds(data, now)

        tasks = []

        if ENABLE_DISCORD:
            def send_discord():
                if send_embeds(configs.DISCORD_WEBHOOK_MORNING, embeds):
                    logger.info("Discord 아침 브리핑 전송 완료")
                else:
                    logger.error("Discord 아침 브리핑 전송 실패")
            tasks.append(send_discord)

        if ENABLE_KAKAO and configs.KAKAO_REST_API_KEY:
            def send_kakao():
                kakao.send_briefing(data, date_str)
                logger.info("KakaoTalk 아침 브리핑 전송 완료")
            tasks.append(send_kakao)

        if not tasks:
            logger.warning("활성화된 알림 채널이 없습니다 (briefing_config.py 의 ENABLE_DISCORD, ENABLE_KAKAO 확인)")
            return

        with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
            futures = [executor.submit(t) for t in tasks]
            for f in as_completed(futures):
                if f.exception():
                    logger.error("브리핑 전송 오류: %s", f.exception())

    except Exception as e:
        logger.error("아침 브리핑 실패: %s", e)
        if ENABLE_DISCORD:
            error_embed(configs.DISCORD_WEBHOOK_MORNING, "아침 브리핑 오류", str(e))


def _call_gemini(now: datetime) -> dict:
    client = genai.Client(api_key=configs.GEMINI_API_KEY)
    date_str = now.strftime("%Y년 %m월 %d일 %A")

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=_PROMPT.format(date=date_str),
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=1.0,
        ),
    )

    raw = response.text.strip()
    raw = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()

    return _normalize_briefing_data(json.loads(raw))


def _normalize_briefing_data(data: dict) -> dict:
    for section in ("ai_news", "stock_news", "stock_picks", "lifestyle_info"):
        items = data.get(section, [])
        if not isinstance(items, list):
            data[section] = []
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url", "")).strip()
            item["url"] = url if url.startswith("https://") else ""
    return data


def _field(name: str, value: str, inline: bool = False) -> dict:
    value = value[:1024] if len(value) > 1024 else value
    return {"name": name[:256], "value": value or "정보 없음", "inline": inline}


def _build_embeds(data: dict, now: datetime) -> list[dict]:
    date_str = now.strftime("%Y년 %m월 %d일")
    embeds = []

    # ── 헤더 ──────────────────────────────────────────
    embeds.append(
        {
            "title": f"🌅  오늘의 브리핑  |  {date_str}",
            "description": "**AI 뉴스 · 증시 · 추천 종목 · 생활정보**\n\u200b",
            "color": COLOR_HEADER,
            "footer": {"text": "Powered by Gemini 2.5 Flash + Google Search"},
        }
    )

    # ── AI 뉴스 ───────────────────────────────────────
    ai_items = data.get("ai_news", [])
    if ai_items:
        fields = [
            _field(
                f"📰  {item['title']}",
                _with_link(f"{item['summary']}\n*출처: {item.get('source', '—')}*", item.get("url", "")),
            )
            for item in ai_items[:AI_NEWS_COUNT]
        ]
        embeds.append({"title": "🤖  AI 업계 뉴스", "color": COLOR_AI_NEWS, "fields": fields})

    # ── 주식 시장 뉴스 ────────────────────────────────
    sn_items = data.get("stock_news", [])
    if sn_items:
        fields = [
            _field(
                f"{_IMPACT_EMOJI.get(item.get('impact', '중립'), '➡️')}  {item['title']}",
                _with_link(item["summary"], item.get("url", "")),
            )
            for item in sn_items[:STOCK_NEWS_COUNT]
        ]
        embeds.append({"title": "📊  증시 영향 뉴스", "color": COLOR_STOCK_NEWS, "fields": fields})

    # ── 추천 종목 ─────────────────────────────────────
    picks = data.get("stock_picks", [])
    if picks:
        fields = [
            _field(
                f"💹  {item['name']}  ({item['ticker']})  ·  {item.get('market', '')}",
                _with_link(item["reason"], item.get("url", "")),
            )
            for item in picks[:STOCK_PICKS_COUNT]
        ]
        embeds.append(
            {
                "title": "🎯  오늘의 주목 종목",
                "color": COLOR_STOCK_PICKS,
                "fields": fields,
                "footer": {"text": "⚠️ 투자 참고용이며 투자 권유가 아닙니다"},
            }
        )

    # ── 생활 정책/혜택 ────────────────────────────────
    life_items = data.get("lifestyle_info", [])
    if life_items:
        fields = [
            _field(
                f"{_CATEGORY_EMOJI.get(item.get('category', '기타'), '📌')}  [{item.get('category', '기타')}]  {item['title']}",
                _with_link(item["content"], item.get("url", "")),
            )
            for item in life_items[:LIFESTYLE_COUNT]
        ]
        embeds.append(
            {"title": "🏙️  생활 정보", "color": COLOR_LIFESTYLE, "fields": fields}
        )

    return embeds


def _with_link(text: str, url: str) -> str:
    if url:
        return f"{text}\n[원문 보기]({url})"
    return text
