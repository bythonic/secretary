import logging
import sys
import time

import pytz
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

import configs
import user_config
from services import calendar_reminder, daily_schedule, gmail_monitor, morning_briefing, reminder as reminder_svc

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  [%(levelname)-8s]  %(name)s  —  %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("secretary")


def main():
    kst = pytz.timezone(configs.TIMEZONE)
    scheduler = BackgroundScheduler(timezone=kst)
    reminder_svc.init(scheduler)

    # ── 아침 브리핑 ─────────────────────────────────────────────────────
    if user_config.ENABLE_MORNING_BRIEFING:
        scheduler.add_job(
            morning_briefing.run,
            CronTrigger(
                hour=user_config.MORNING_BRIEFING_HOUR,
                minute=user_config.MORNING_BRIEFING_MINUTE,
                timezone=kst,
            ),
            id="morning_briefing",
            name="아침 브리핑",
            max_instances=1,
            misfire_grace_time=600,
        )

    # ── 저녁 브리핑 ─────────────────────────────────────────────────────
    if user_config.ENABLE_EVENING_BRIEFING:
        scheduler.add_job(
            morning_briefing.run,
            CronTrigger(
                hour=user_config.EVENING_BRIEFING_HOUR,
                minute=user_config.EVENING_BRIEFING_MINUTE,
                timezone=kst,
            ),
            id="evening_briefing",
            name="저녁 브리핑",
            max_instances=1,
            misfire_grace_time=600,
        )

    # ── 오늘 일정 전체 조회 ──────────────────────────────────────────────
    if user_config.ENABLE_DAILY_SCHEDULE:
        scheduler.add_job(
            daily_schedule.run,
            CronTrigger(
                hour=user_config.DAILY_SCHEDULE_HOUR,
                minute=user_config.DAILY_SCHEDULE_MINUTE,
                timezone=kst,
            ),
            id="daily_schedule",
            name="전체 일정",
            max_instances=1,
            misfire_grace_time=600,
        )

    # ── Gmail 모니터 ─────────────────────────────────────────────────────
    if user_config.ENABLE_GMAIL_MONITOR:
        scheduler.add_job(
            gmail_monitor.run,
            IntervalTrigger(seconds=user_config.GMAIL_CHECK_INTERVAL),
            id="gmail_monitor",
            name="Gmail 모니터",
            max_instances=1,
            misfire_grace_time=60,
        )

    # ── 캘린더 리마인더 ──────────────────────────────────────────────────
    if user_config.ENABLE_CALENDAR_REMINDER:
        scheduler.add_job(
            calendar_reminder.run,
            IntervalTrigger(seconds=60),
            id="calendar_reminder",
            name="캘린더 리마인더",
            max_instances=1,
            misfire_grace_time=30,
        )

    scheduler.start()

    # ── 시작 로그 ────────────────────────────────────────────────────────
    logger.info("═" * 52)
    logger.info("  비서 서비스 시작")
    if user_config.ENABLE_MORNING_BRIEFING:
        logger.info("  아침 브리핑   : 매일 %02d:%02d KST",
                    user_config.MORNING_BRIEFING_HOUR, user_config.MORNING_BRIEFING_MINUTE)
    if user_config.ENABLE_EVENING_BRIEFING:
        logger.info("  저녁 브리핑   : 매일 %02d:%02d KST",
                    user_config.EVENING_BRIEFING_HOUR, user_config.EVENING_BRIEFING_MINUTE)
    if user_config.ENABLE_GMAIL_MONITOR:
        logger.info("  Gmail 확인    : %d초마다", user_config.GMAIL_CHECK_INTERVAL)
    if user_config.ENABLE_CALENDAR_REMINDER:
        logger.info("  캘린더 확인   : 60초마다")
    if user_config.ENABLE_DISCORD_BOT:
        logger.info("  AI 비서 봇    : Discord 채널 ID %s",
                    configs.DISCORD_ASSISTANT_CHANNEL_ID or "미설정")
    logger.info("═" * 52)

    # ── Discord 봇 or 단순 대기 ──────────────────────────────────────────
    if user_config.ENABLE_DISCORD_BOT:
        if not configs.DISCORD_BOT_TOKEN:
            logger.error("DISCORD_BOT_TOKEN 이 설정되지 않았습니다. .env 를 확인하세요.")
            scheduler.shutdown()
            sys.exit(1)

        # Discord 봇이 메인 스레드의 이벤트 루프를 점유 (blocking)
        from integrations.discord.bot import bot
        try:
            bot.run(configs.DISCORD_BOT_TOKEN, log_handler=None)
        finally:
            scheduler.shutdown(wait=False)
            logger.info("서비스 종료")
    else:
        # 봇 없이 스케줄러만 실행 — Ctrl+C 로 종료
        try:
            while True:
                time.sleep(60)
        except (KeyboardInterrupt, SystemExit):
            scheduler.shutdown(wait=False)
            logger.info("서비스 종료")


if __name__ == "__main__":
    main()
