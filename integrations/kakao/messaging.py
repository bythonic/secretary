import json
import logging

import requests

import configs

logger = logging.getLogger(__name__)

_TOKEN_URL = "https://kauth.kakao.com/oauth/token"
_MEMO_URL = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
_DUMMY_LINK = {"web_url": "https://kakao.com", "mobile_web_url": "https://kakao.com"}
_MAX_SECTION_ITEMS = 3

# 런타임 중 갱신된 액세스 토큰 캐시
_access_token: str = ""


def send_briefing(data: dict, date_str: str) -> bool:
    """아침 브리핑 데이터를 카카오톡 나에게 보내기로 전송"""
    token = _get_access_token()
    if not token:
        return False

    messages = _build_messages(data, date_str)
    success = True
    for msg in messages:
        if not _send(token, msg):
            success = False
    return success


# ── 토큰 관리 ───────────────────────────────────────────────────────────────

def _get_access_token() -> str:
    global _access_token
    if _access_token:
        return _access_token

    if not configs.KAKAO_REFRESH_TOKEN or not configs.KAKAO_REST_API_KEY:
        logger.error("KAKAO_REST_API_KEY 또는 KAKAO_REFRESH_TOKEN 이 설정되지 않았습니다")
        return ""

    token = _refresh_token()
    _access_token = token
    return token


def _refresh_token() -> str:
    try:
        payload = {
            "grant_type": "refresh_token",
            "client_id": configs.KAKAO_REST_API_KEY,
            "refresh_token": configs.KAKAO_REFRESH_TOKEN,
        }
        if configs.KAKAO_CLIENT_SECRET:
            payload["client_secret"] = configs.KAKAO_CLIENT_SECRET

        resp = requests.post(
            _TOKEN_URL,
            data=payload,
            timeout=10,
        )
        if resp.status_code != 200:
            logger.error("카카오 토큰 갱신 실패: %s %s", resp.status_code, resp.text[:200])
            return ""
        body = resp.json()
        # refresh_token 이 새로 발급된 경우 로그로 알림 (수동으로 .env 업데이트 필요)
        if "refresh_token" in body:
            logger.warning(
                "카카오 refresh_token 이 갱신되었습니다. .env 의 KAKAO_REFRESH_TOKEN 을 아래 값으로 교체하세요:\n%s",
                body["refresh_token"],
            )
        return body.get("access_token", "")
    except Exception as e:
        logger.error("카카오 토큰 갱신 오류: %s", e)
        return ""


# ── 메시지 전송 ─────────────────────────────────────────────────────────────

def _send(access_token: str, template: dict) -> bool:
    try:
        resp = requests.post(
            _MEMO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            data={"template_object": json.dumps(template, ensure_ascii=False)},
            timeout=10,
        )
        if resp.status_code == 200:
            return True
        logger.error("카카오 메시지 전송 실패: %s %s", resp.status_code, resp.text[:200])
        return False
    except Exception as e:
        logger.error("카카오 메시지 전송 오류: %s", e)
        return False


# ── 메시지 빌드 ─────────────────────────────────────────────────────────────

def _build_messages(data: dict, date_str: str) -> list[dict]:
    messages = []

    # ── 헤더 ──────────────────────────────────────────
    messages.append(_text_template(
        f"🌅 오늘의 브리핑 | {date_str}\nAI 뉴스 · 증시 · 추천 종목 · 서울 직장인 생활정보"
    ))

    # ── AI 뉴스 ───────────────────────────────────────
    ai_items = data.get("ai_news", [])
    if len(ai_items) >= 2:
        messages.extend(_section_messages(
            "🤖 AI 업계 뉴스",
            [
                (
                    f"{item['title']}\n{item['summary']}\n출처: {item.get('source', '-')}",
                    item.get("url", ""),
                )
                for item in ai_items[:_MAX_SECTION_ITEMS]
            ],
        ))

    # ── 증시 영향 뉴스 ────────────────────────────────
    _IMPACT = {"긍정적": "📈", "부정적": "📉", "중립": "➡️"}
    sn_items = data.get("stock_news", [])
    if len(sn_items) >= 2:
        messages.extend(_section_messages(
            "📊 증시 영향 뉴스",
            [
                (
                    f"{_IMPACT.get(item.get('impact', '중립'), '➡️')} {item['title']}\n"
                    f"영향: {item.get('impact', '중립')}\n{item['summary']}",
                    item.get("url", ""),
                )
                for item in sn_items[:_MAX_SECTION_ITEMS]
            ],
        ))

    # ── 추천 종목 ─────────────────────────────────────
    picks = data.get("stock_picks", [])
    if len(picks) >= 2:
        messages.extend(_section_messages(
            "🎯 오늘의 주목 종목",
            [
                (
                    f"💹 {item['name']} ({item['ticker']}) · {item.get('market', '')}\n"
                    f"{item['reason']}",
                    item.get("url", ""),
                )
                for item in picks[:_MAX_SECTION_ITEMS]
            ],
        ))

    # ── 생활 정책/혜택 ────────────────────────────────
    _CAT = {"주거": "🏠", "금융": "💰", "건강": "💊", "문화": "🎭", "교통": "🚇", "기타": "📌"}
    life_items = data.get("lifestyle_info", [])
    if len(life_items) >= 2:
        messages.extend(_section_messages(
            "🏙️ 서울 직장인 생활 정보",
            [
                (
                    f"{_CAT.get(item.get('category', '기타'), '📌')} [{item.get('category', '기타')}] {item['title']}\n"
                    f"{item['content']}",
                    item.get("url", ""),
                )
                for item in life_items[:_MAX_SECTION_ITEMS]
            ],
        ))

    return messages


def _section_messages(header: str, items: list[tuple[str, str]]) -> list[dict]:
    messages = [_text_template(header)]
    messages.extend(_text_template(text, url) for text, url in items)
    return messages


def _text_template(text: str, url: str = "") -> dict:
    link = {"web_url": url, "mobile_web_url": url} if url else _DUMMY_LINK
    return {
        "object_type": "text",
        "text": _cut(text, 200),
        "link": link,
        "button_title": "원문 보기" if url else "확인",
    }


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"
