import asyncio
import logging
from datetime import datetime

import discord
import pytz

import configs
from services import reminder as reminder_svc
from services.assistant import ask
from services.reminder_intent import parse as parse_reminder_intent

logger = logging.getLogger(__name__)

intents = discord.Intents.default()
intents.message_content = True

bot = discord.Client(intents=intents)

_CHANNEL_ID: int = int(configs.DISCORD_ASSISTANT_CHANNEL_ID) if configs.DISCORD_ASSISTANT_CHANNEL_ID else 0

# 채널별 대화 히스토리: {channel_id: [{"role": ..., "parts": ...}, ...]}
_history: dict[int, list[dict]] = {}
MAX_TURNS = 10  # 유지할 최대 왕복 수 (user+model 쌍)


@bot.event
async def on_ready():
    logger.info("Discord 봇 로그인 완료: %s (ID: %s)", bot.user, bot.user.id)
    loop = asyncio.get_event_loop()
    reminder_svc.set_discord(bot, loop)
    if _CHANNEL_ID:
        ch = bot.get_channel(_CHANNEL_ID)
        if ch:
            await ch.send("✅ 비서 서비스가 시작됐습니다. 무엇이든 질문하세요!\n> `!초기화` 를 입력하면 대화 기록을 지웁니다.")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return
    if _CHANNEL_ID and message.channel.id != _CHANNEL_ID:
        return

    text = message.content.strip()
    if not text:
        return

    # 대화 초기화 커맨드
    if text == "!초기화":
        _history.pop(message.channel.id, None)
        await message.reply("🗑️ 대화 기록을 초기화했습니다.")
        return

    logger.info("질문 수신: %s | '%s'", message.author, text[:80])

    # ── 리마인더 인텐트 감지 ──────────────────────────────────────────────
    async with message.channel.typing():
        intent = await asyncio.to_thread(parse_reminder_intent, text)

    action = intent.get("action", "none")

    if action == "create":
        reply = await asyncio.to_thread(_handle_create, intent, message.channel.id)
        await message.reply(reply)
        return

    if action == "list":
        await message.reply(_handle_list())
        return

    if action in ("cancel", "cancel_desc"):
        reply = await asyncio.to_thread(_handle_cancel, intent)
        await message.reply(reply)
        return

    # ── 일반 질문 → Gemini 어시스턴트 ────────────────────────────────────
    channel_id = message.channel.id
    current_history = _history.get(channel_id, [])

    async with message.channel.typing():
        answer, updated_history = await asyncio.to_thread(ask, text, current_history)

    max_messages = MAX_TURNS * 2
    _history[channel_id] = updated_history[-max_messages:]

    chunks = _split(answer, limit=1900)
    for i, chunk in enumerate(chunks):
        if i == 0:
            await message.reply(chunk)
        else:
            await message.channel.send(chunk)


# ── 리마인더 핸들러 ──────────────────────────────────────────────────────────

def _handle_create(intent: dict, channel_id: int) -> str:
    try:
        dt = datetime.fromisoformat(intent["dt"])
        msg = intent.get("message", "알림")
        reminder = reminder_svc.add(dt, msg, channel_id)

        kst = pytz.timezone(configs.TIMEZONE)
        dt_str = dt.astimezone(kst).strftime("%m월 %d일 %H:%M")
        return (
            f"✅ 리마인더 등록 완료!\n"
            f"> **{dt_str}** 에 알려드릴게요: {msg}\n"
            f"> ID: `{reminder['id']}`"
        )
    except Exception as e:
        logger.error("리마인더 등록 오류: %s", e)
        return f"⚠️ 리마인더 등록에 실패했습니다: {e}"


def _handle_list() -> str:
    reminders = reminder_svc.list_all()
    if not reminders:
        return "📋 등록된 리마인더가 없습니다."

    kst = pytz.timezone(configs.TIMEZONE)
    lines = ["📋 **등록된 리마인더**\n"]
    for r in reminders:
        dt = datetime.fromisoformat(r["dt"]).astimezone(kst)
        dt_str = dt.strftime("%m월 %d일(%a) %H:%M")
        lines.append(f"• `{r['id']}` | **{dt_str}** | {r['message']}")
    lines.append("\n> 취소하려면 `<내용> 알림 취소해줘` 또는 `<ID> 리마인더 취소해줘` 라고 말해주세요.")
    return "\n".join(lines)


def _handle_cancel(intent: dict) -> str:
    action = intent.get("action")

    if action == "cancel":
        rid = intent.get("id", "").strip()
        if reminder_svc.cancel(rid):
            return f"🗑️ 리마인더 `{rid}` 를 취소했습니다."
        return f"⚠️ ID `{rid}` 에 해당하는 리마인더를 찾을 수 없습니다."

    # cancel_desc
    desc = intent.get("description", "").strip()
    cancelled = reminder_svc.cancel_by_desc(desc)
    if cancelled:
        ids = ", ".join(f"`{i}`" for i in cancelled)
        return f"🗑️ 리마인더 {ids} 를 취소했습니다."
    return f"⚠️ **{desc}** 에 해당하는 리마인더를 찾을 수 없습니다."


# ── 유틸 ─────────────────────────────────────────────────────────────────────

def _split(text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return [text]

    chunks, current, current_len = [], [], 0
    for line in text.splitlines(keepends=True):
        if current_len + len(line) > limit and current:
            chunks.append("".join(current))
            current, current_len = [], 0
        current.append(line)
        current_len += len(line)

    if current:
        chunks.append("".join(current))

    return chunks
