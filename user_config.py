# ╔══════════════════════════════════════════════════════════════════════╗
# ║                  ⚙️  SECRETARY 전체 커스터마이징 설정                  ║
# ║                                                                      ║
# ║  수정은 이 파일에서만 하세요.                                            ║
# ║  API 키·토큰·URL 등 민감한 정보는 .env 파일에 입력하세요.                 ║
# ╚══════════════════════════════════════════════════════════════════════╝


# ════════════════════════════════════════════════════════════════════════
#  1. 기능 ON / OFF
#     True → 활성화 / False → 비활성화 (API 키가 없으면 반드시 False)
# ════════════════════════════════════════════════════════════════════════

# ── 브리핑 ──────────────────────────────────────────────────────────────
# Gemini AI 가 인터넷을 검색해 뉴스·증시·생활정보를 요약해서 전송합니다.
#   → 관련 코드 : services/morning_briefing.py
#   → 필요한 키 : .env GEMINI_API_KEY
ENABLE_MORNING_BRIEFING = True   # 아침 브리핑 (기본 10:00)
ENABLE_EVENING_BRIEFING = True   # 저녁 브리핑 (기본 18:10)

# ── Gmail 모니터 ─────────────────────────────────────────────────────────
# 새 중요 메일이 오면 Discord 로 즉시 알림을 보냅니다.
#   → 관련 코드 : services/gmail_monitor.py
#   → 필요한 키 : credentials.json (Google OAuth2)
ENABLE_GMAIL_MONITOR = True

# ── 캘린더 ──────────────────────────────────────────────────────────────
# Google Calendar 의 일정을 조회·알림합니다.
#   → 관련 코드 : services/daily_schedule.py, services/calendar_reminder.py
#   → 필요한 키 : credentials.json (Google OAuth2)
ENABLE_DAILY_SCHEDULE    = True  # 매일 아침 오늘 전체 일정 Discord 전송
ENABLE_CALENDAR_REMINDER = True  # 일정 30분/5분 전 리마인더 Discord 전송

# ── Discord 봇 (AI 비서 채팅) ────────────────────────────────────────────
# Discord 채널에서 메시지를 보내면 Gmail·Calendar 데이터를 참고해 Gemini 가 답변합니다.
#   → 관련 코드 : integrations/discord/bot.py, services/assistant.py
#   → 필요한 키 : .env DISCORD_BOT_TOKEN, DISCORD_ASSISTANT_CHANNEL_ID
ENABLE_DISCORD_BOT = True

# ── Discord 웹훅 알림 ────────────────────────────────────────────────────
# 브리핑·메일·캘린더 알림을 Discord 웹훅으로 전송합니다.
#   → 관련 코드 : integrations/discord/webhook.py
#   → 필요한 키 : .env DISCORD_WEBHOOK_MORNING, DISCORD_WEBHOOK_GMAIL, DISCORD_WEBHOOK_CALENDAR
ENABLE_DISCORD = True

# ── 카카오톡 나에게 보내기 ────────────────────────────────────────────────
# 브리핑을 카카오톡으로도 전송합니다.
#   → 관련 코드 : integrations/kakao/messaging.py
#   → 필요한 키 : .env KAKAO_REST_API_KEY, KAKAO_REFRESH_TOKEN
ENABLE_KAKAO = True

# ── Discord 채팅 리마인더 ─────────────────────────────────────────────────
# Discord 봇 채팅으로 원하는 시각에 알림을 예약할 수 있습니다.
#   예) "내일 오후 2시에 우산 챙기라고 알려줘"
#       "등록된 알림 목록 보여줘"
#       "우산 알림 취소해줘"
#   → 관련 코드 : services/reminder.py, services/reminder_intent.py
#   → 필요 조건 : ENABLE_DISCORD_BOT = True
#
# REMINDER_SYNC_TO_GOOGLE_CALENDAR
#   True  → 리마인더 등록 시 Google Calendar 에도 이벤트를 동시에 생성합니다.
#           캘린더 앱(모바일 포함)에서도 알림을 받을 수 있습니다.
#           ⚠️  True 로 설정 시 token.json 의 권한(scope)이 바뀌므로
#               'python setup_auth.py' 를 다시 실행해 재인증이 필요합니다.
#   False → Discord 채널 알림만 사용합니다. (기본값, 재인증 불필요)
REMINDER_SYNC_TO_GOOGLE_CALENDAR = False


# ════════════════════════════════════════════════════════════════════════
#  2. 스케줄 설정
#     각 기능의 실행 시각과 주기를 조절하세요.
#     → 반영 위치 : main.py (APScheduler 등록)
# ════════════════════════════════════════════════════════════════════════

MORNING_BRIEFING_HOUR   = 10   # 아침 브리핑 시각 - 시 (0~23)
MORNING_BRIEFING_MINUTE = 0    # 아침 브리핑 시각 - 분 (0~59)

EVENING_BRIEFING_HOUR   = 18   # 저녁 브리핑 시각 - 시 (0~23)
EVENING_BRIEFING_MINUTE = 10   # 저녁 브리핑 시각 - 분 (0~59)

DAILY_SCHEDULE_HOUR     = 10   # 오늘 일정 전송 시각 - 시 (0~23)
DAILY_SCHEDULE_MINUTE   = 0    # 오늘 일정 전송 시각 - 분 (0~59)

GMAIL_CHECK_INTERVAL    = 300  # Gmail 새 메일 확인 주기 (초 단위, 기본 300 = 5분)


# ════════════════════════════════════════════════════════════════════════
#  3. Discord 브리핑 임베드 색상
#     0x 뒤에 6자리 HEX 색상 코드를 입력하세요.
#     → 반영 위치 : services/morning_briefing.py > _build_embeds()
#
#  ┌───────────────────────────────────────────────────────────────────┐
#  │  색상 참고표                                                        │
#  │  빨강 계열  : 0xE74C3C  0xC0392B  0xFF6B6B  0xFF7675             │
#  │  주황 계열  : 0xE67E22  0xF39C12  0xFF9F43  0xFECDA1             │
#  │  노랑 계열  : 0xF1C40F  0xFFD32A  0xFECA57  0xF9CA24             │
#  │  초록 계열  : 0x2ECC71  0x27AE60  0x1ABC9C  0x6AB04C             │
#  │  청록 계열  : 0x00CEC9  0x55EFC4  0x81ECEC  0x00B894             │
#  │  파랑 계열  : 0x3498DB  0x2980B9  0x74B9FF  0x0984E3             │
#  │  보라 계열  : 0x9B59B6  0x8E44AD  0xA29BFE  0x6C5CE7             │
#  │  분홍 계열  : 0xFD79A8  0xE84393  0xFF7675  0xFDADB1             │
#  │  회색/검정  : 0x2C3E50  0x23272A  0x636E72  0x95A5A6             │
#  └───────────────────────────────────────────────────────────────────┘
# ════════════════════════════════════════════════════════════════════════

BRIEFING_COLOR_HEADER      = 0x23272A  # 브리핑 헤더 카드
BRIEFING_COLOR_AI_NEWS     = 0x9B59B6  # AI 뉴스 섹션
BRIEFING_COLOR_STOCK_NEWS  = 0x3498DB  # 증시 뉴스 섹션
BRIEFING_COLOR_STOCK_PICKS = 0x2ECC71  # 추천 종목 섹션
BRIEFING_COLOR_LIFESTYLE   = 0xE67E22  # 생활 정보 섹션


# ════════════════════════════════════════════════════════════════════════
#  4. AI 브리핑 프롬프트 커스터마이징
#     → 반영 위치 : services/morning_briefing.py > _PROMPT 템플릿
# ════════════════════════════════════════════════════════════════════════

# PROMPT_PERSONA : AI 비서가 어떤 사람을 위해 일하는지 설명합니다.
#   "당신은 {PROMPT_PERSONA}을 위한 개인 비서입니다" 문장에 삽입됩니다.
#   예) "20대 대학원생"  /  "40대 부산 거주 직장인"  /  "재택근무 프리랜서"
PROMPT_PERSONA = "30대 서울 1인 자취 직장인"

# PROMPT_LIFESTYLE_FOCUS : 생활 정보 섹션의 타겟 독자를 지정합니다.
#   PROMPT_PERSONA 와 같게 두거나, 더 구체적으로 적어도 됩니다.
#   예) "부산 거주 30대"  /  "육아 중인 맞벌이 부부"  /  "서울 강남구 거주자"
PROMPT_LIFESTYLE_FOCUS = "30대 서울 1인 자취 직장인"

# 각 섹션의 항목 수 (숫자가 클수록 메시지가 길어집니다)
BRIEFING_AI_NEWS_COUNT     = 5   # AI 뉴스 개수       (권장: 3~5)
BRIEFING_STOCK_NEWS_COUNT  = 5   # 증시 뉴스 개수     (권장: 3~5)
BRIEFING_STOCK_PICKS_COUNT = 3   # 추천 종목 개수     (권장: 2~3)
BRIEFING_LIFESTYLE_COUNT   = 3   # 생활 정보 개수     (권장: 2~3)
