import logging
import requests

logger = logging.getLogger(__name__)

# Discord 제한: 임베드 최대 10개 / 전체 6000자 / field value 1024자
MAX_FIELD_VALUE = 1024
MAX_TITLE = 256
MAX_EMBEDS_PER_MESSAGE = 10
MAX_EMBED_CHARS_PER_MESSAGE = 6000


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def send_embeds(webhook_url: str, embeds: list[dict]) -> bool:
    """Discord 웹훅으로 임베드 전송.

    Discord는 한 요청당 임베드 10개 이하, 전체 임베드 텍스트 길이 6000자 이하 제한이 있다.
    """
    if not webhook_url or not webhook_url.startswith("https://discord.com"):
        logger.error("유효하지 않은 웹훅 URL")
        return False

    success = True
    for chunk in _chunk_embeds(embeds):
        success = success and _post(webhook_url, {"embeds": chunk})
    return success


def _chunk_embeds(embeds: list[dict]) -> list[list[dict]]:
    chunks: list[list[dict]] = []
    current: list[dict] = []
    current_chars = 0

    for embed in embeds:
        embed_chars = _embed_length(embed)
        would_exceed_count = len(current) >= MAX_EMBEDS_PER_MESSAGE
        would_exceed_chars = current and current_chars + embed_chars > MAX_EMBED_CHARS_PER_MESSAGE

        if would_exceed_count or would_exceed_chars:
            chunks.append(current)
            current = []
            current_chars = 0

        current.append(embed)
        current_chars += embed_chars

    if current:
        chunks.append(current)

    return chunks


def _embed_length(embed: dict) -> int:
    total = 0
    for key in ("title", "description", "footer"):
        value = embed.get(key)
        if isinstance(value, str):
            total += len(value)
        elif isinstance(value, dict):
            total += len(str(value.get("text", "")))

    author = embed.get("author")
    if isinstance(author, dict):
        total += len(str(author.get("name", "")))

    for field in embed.get("fields", []):
        if isinstance(field, dict):
            total += len(str(field.get("name", "")))
            total += len(str(field.get("value", "")))

    return total


def _post(webhook_url: str, payload: dict) -> bool:
    try:
        response = requests.post(
            webhook_url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=15,
        )
        if response.status_code in (200, 204):
            return True
        logger.error("Discord 전송 실패: %s %s", response.status_code, response.text[:200])
        return False
    except Exception as e:
        logger.error("Discord 웹훅 오류: %s", e)
        return False


def error_embed(webhook_url: str, title: str, message: str) -> None:
    """에러 알림 임베드"""
    send_embeds(
        webhook_url,
        [{"title": f"⚠️ {title}", "description": _truncate(message, 2000), "color": 0xFF0000}],
    )
