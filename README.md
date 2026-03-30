# Secretary — 개인 AI 비서 자동화

Google Gmail / Calendar, Discord, KakaoTalk 을 연결해 동작하는 개인 비서 자동화 프로젝트입니다.
Gemini + Google Search 로 매일 아침저녁 브리핑을 생성하고, Discord 채팅으로 일정·메일을 조회하거나 원하는 시각에 알림을 예약할 수 있습니다.

---

## 기능 목록

| 기능 | 설명 |
|---|---|
| **아침 / 저녁 브리핑** | Gemini + Google Search 로 AI 뉴스, 증시, 추천 종목, 생활 정보를 수집해 Discord · KakaoTalk 으로 전송 |
| **Gmail 신규 메일 알림** | 중요 메일이 도착하면 즉시 Discord 로 알림 |
| **캘린더 일정 리마인더** | Google Calendar 일정 30분·5분 전 Discord 알림 |
| **오늘 전체 일정 요약** | 매일 지정 시각에 오늘 일정 전체를 Discord 로 전송 |
| **Discord AI 비서 채팅** | Discord 채널에서 질문하면 Gmail·Calendar 데이터를 참고해 Gemini 가 답변 (대화 히스토리 유지) |
| **Discord 리마인더 예약** | 채팅으로 원하는 시각에 알림 예약·목록 조회·취소 가능 |
| **Google Calendar 동기화** | 리마인더를 Google Calendar 이벤트로도 동시 생성 (옵션) |

---

## 프로젝트 구성

```
secretary/
├── main.py                          # 서비스 진입점. 스케줄러 시작, Discord 봇 실행
├── configs.py                       # .env 환경 변수 로드
├── user_config.py                   # ⭐ 사용자 커스터마이징 설정 (여기만 수정)
├── setup_auth.py                    # Google OAuth 최초 인증 스크립트
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── credentials.json                 # Google OAuth 앱 자격증명 (직접 발급)
├── token.json                       # Google 액세스 토큰 (setup_auth.py 로 생성)
├── data/                            # 상태 파일 저장 (Gmail, Calendar, 리마인더)
├── services/
│   ├── morning_briefing.py          # 아침/저녁 브리핑 생성 및 전송
│   ├── gmail_monitor.py             # Gmail 신규 메일 감지 및 알림
│   ├── calendar_reminder.py         # 캘린더 30분/5분 전 리마인더
│   ├── daily_schedule.py            # 오늘 전체 일정 요약 전송
│   ├── assistant.py                 # Discord AI 비서 (Gmail+Calendar 컨텍스트)
│   ├── reminder.py                  # 채팅 리마인더 등록/취소/발화
│   └── reminder_intent.py           # Gemini 기반 리마인더 인텐트 파싱
├── integrations/
│   ├── google/
│   │   ├── auth.py                  # Google OAuth2 토큰 관리
│   │   ├── gmail.py                 # Gmail API 연동
│   │   └── calendar_api.py          # Calendar API 연동 (읽기 + 이벤트 생성/삭제)
│   ├── discord/
│   │   ├── bot.py                   # Discord 봇 이벤트 처리
│   │   └── webhook.py               # Discord 웹훅 전송
│   └── kakao/
│       └── messaging.py             # KakaoTalk 나에게 보내기
```

---

## 사전 준비

실행에 앞서 아래 세 가지를 준비해야 합니다.

1. `.env` 파일 — API 키·토큰·URL 등 민감한 설정
2. `credentials.json` — Google Cloud OAuth 앱 자격증명
3. `token.json` — Google 액세스 토큰 (`setup_auth.py` 로 생성)

### 1. `.env` 준비

프로젝트 루트에 `.env` 파일을 아래 형식으로 만듭니다.
사용하지 않는 서비스 항목은 빈칸으로 두어도 됩니다.

```dotenv
# ── Gemini AI ─────────────────────────────────────────────
GEMINI_API_KEY=your_gemini_api_key

# ── Discord 웹훅 (브리핑·메일·캘린더 알림용) ──────────────
DISCORD_WEBHOOK_MORNING=https://discord.com/api/webhooks/...
DISCORD_WEBHOOK_GMAIL=https://discord.com/api/webhooks/...
DISCORD_WEBHOOK_CALENDAR=https://discord.com/api/webhooks/...

# ── Discord 봇 (AI 비서 채팅·리마인더용) ──────────────────
DISCORD_BOT_TOKEN=your_bot_token
DISCORD_ASSISTANT_CHANNEL_ID=123456789012345678

# ── Google OAuth2 ─────────────────────────────────────────
GOOGLE_CREDENTIALS_PATH=credentials.json
GOOGLE_TOKEN_PATH=token.json

# ── KakaoTalk 나에게 보내기 ───────────────────────────────
KAKAO_REST_API_KEY=your_kakao_rest_api_key
KAKAO_CLIENT_SECRET=your_kakao_client_secret
KAKAO_REFRESH_TOKEN=your_kakao_refresh_token

# ── 공통 ─────────────────────────────────────────────────
TIMEZONE=Asia/Seoul
```

#### Gemini API 키 발급

1. [Google AI Studio](https://aistudio.google.com) 접속
2. **Get API key** 클릭 → 새 API 키 생성
3. 발급된 키를 `GEMINI_API_KEY` 에 입력

#### Discord 웹훅 URL 발급

알림을 받을 Discord 채널마다 웹훅을 생성합니다.

1. Discord 채널 → **채널 편집 → 연동 → 웹후크 → 새 웹후크**
2. 이름 지정 후 **웹후크 URL 복사**
3. 용도에 맞게 `.env` 에 입력 (채널을 하나로 통합해도 됩니다)

#### Discord 봇 토큰 발급

1. [Discord Developer Portal](https://discord.com/developers/applications) 접속
2. **New Application** → 앱 이름 입력
3. 좌측 **Bot** 탭 → **Reset Token** → 토큰 복사 → `DISCORD_BOT_TOKEN` 에 입력
4. 같은 화면에서 **MESSAGE CONTENT INTENT** 활성화 (필수)
5. 좌측 **OAuth2 → URL Generator** 에서 `bot` 스코프 + `Send Messages`, `Read Message History` 권한 선택
6. 생성된 URL 로 봇을 서버에 초대

#### Discord 채널 ID 확인

1. Discord 설정 → **고급 → 개발자 모드** 활성화
2. 봇이 사용할 채널 우클릭 → **ID 복사** → `DISCORD_ASSISTANT_CHANNEL_ID` 에 입력

### 2. `credentials.json` 준비

Google Cloud Console 에서 OAuth 2.0 데스크톱 앱 자격증명을 발급합니다.

1. [Google Cloud Console](https://console.cloud.google.com) 접속
2. 새 프로젝트 생성
3. **API 및 서비스 → 라이브러리** 에서 아래 API 활성화
   - `Gmail API`
   - `Google Calendar API`
4. **OAuth 동의 화면** 설정
   - 사용자 유형: **외부**
   - 테스트 사용자에 본인 Gmail 추가
5. **사용자 인증 정보 → OAuth 2.0 클라이언트 ID 만들기**
   - 애플리케이션 유형: **데스크톱 앱**
6. JSON 다운로드 → 파일명을 `credentials.json` 으로 변경 → 프로젝트 루트에 저장

### 3. `token.json` 준비

`token.json` 은 컨테이너가 자동 생성하지 않으므로, 최초 1회는 로컬에서 인증해야 합니다.

```powershell
python setup_auth.py
```

브라우저가 열리면 Google 계정으로 로그인 → 권한 허용 → 완료되면 `token.json` 이 생성됩니다.

> **⚠️ 재인증이 필요한 경우**
> 기존 `token.json` 이 있더라도 아래 상황에서는 삭제 후 `setup_auth.py` 를 다시 실행하세요.
> - `user_config.py` 의 `REMINDER_SYNC_TO_GOOGLE_CALENDAR` 를 `True` 로 변경했을 때
>   (Calendar 쓰기 권한이 새로 필요합니다)
> - `token.json` 오류 메시지가 표시될 때

---

## user_config.py 커스터마이징

**`user_config.py`** 한 파일에서 모든 기능을 on/off 하고 시각·색상·프롬프트를 조정할 수 있습니다.
`.env` 나 다른 파일은 건드리지 않아도 됩니다.

### 1. 기능 ON / OFF

```python
# 브리핑 (Gemini + Google Search 로 뉴스·증시·생활정보 수집)
ENABLE_MORNING_BRIEFING = True   # 아침 브리핑
ENABLE_EVENING_BRIEFING = True   # 저녁 브리핑

# Gmail 신규 메일 → Discord 알림
ENABLE_GMAIL_MONITOR = True

# Google Calendar 일정 리마인더 및 오늘 일정 요약
ENABLE_DAILY_SCHEDULE    = True
ENABLE_CALENDAR_REMINDER = True

# Discord AI 비서 채팅 + 리마인더 예약
ENABLE_DISCORD_BOT = True

# Discord 웹훅 알림 (브리핑·메일·캘린더)
ENABLE_DISCORD = True

# KakaoTalk 나에게 보내기 (브리핑)
ENABLE_KAKAO = True
```

> API 키가 없는 서비스는 반드시 `False` 로 설정하세요.

### 2. 리마인더 설정

```python
# Discord 채팅으로 예약한 리마인더를 Google Calendar 에도 동기화할지 여부
# True  → 리마인더 등록 시 Google Calendar(primary) 에 이벤트를 함께 생성
#         캘린더 앱(모바일 포함)의 팝업 알림도 함께 받을 수 있음
#         ⚠️ True 로 바꾸면 token.json 삭제 후 setup_auth.py 재실행 필요
# False → Discord 채널 메시지 알림만 사용 (기본값, 재인증 불필요)
REMINDER_SYNC_TO_GOOGLE_CALENDAR = False
```

### 3. 스케줄 설정

```python
MORNING_BRIEFING_HOUR   = 10   # 아침 브리핑 시 (0~23)
MORNING_BRIEFING_MINUTE = 0    # 아침 브리핑 분 (0~59)

EVENING_BRIEFING_HOUR   = 18   # 저녁 브리핑 시
EVENING_BRIEFING_MINUTE = 10   # 저녁 브리핑 분

DAILY_SCHEDULE_HOUR     = 10   # 오늘 일정 요약 전송 시
DAILY_SCHEDULE_MINUTE   = 0

GMAIL_CHECK_INTERVAL    = 300  # Gmail 확인 주기 (초). 기본 300 = 5분
```

### 4. 브리핑 섹션 개수

```python
BRIEFING_AI_NEWS_COUNT     = 5   # AI 뉴스 개수       (권장 3~5)
BRIEFING_STOCK_NEWS_COUNT  = 5   # 증시 뉴스 개수     (권장 3~5)
BRIEFING_STOCK_PICKS_COUNT = 3   # 추천 종목 개수     (권장 2~3)
BRIEFING_LIFESTYLE_COUNT   = 3   # 생활 정보 개수     (권장 2~3)
```

### 5. 브리핑 임베드 색상

Discord 브리핑 카드의 좌측 선 색상을 HEX 코드로 지정합니다.

```python
BRIEFING_COLOR_HEADER      = 0x23272A  # 헤더 카드
BRIEFING_COLOR_AI_NEWS     = 0x9B59B6  # AI 뉴스
BRIEFING_COLOR_STOCK_NEWS  = 0x3498DB  # 증시 뉴스
BRIEFING_COLOR_STOCK_PICKS = 0x2ECC71  # 추천 종목
BRIEFING_COLOR_LIFESTYLE   = 0xE67E22  # 생활 정보
```

색상 참고: `0xE74C3C`(빨강) / `0xF39C12`(주황) / `0x2ECC71`(초록) / `0x3498DB`(파랑) / `0x9B59B6`(보라)

### 6. AI 브리핑 프롬프트 커스터마이징

Gemini 에게 "어떤 사람을 위한 비서인지" 알려주면 브리핑 내용이 맞춤화됩니다.

```python
# 비서가 섬기는 사람을 한 줄로 설명합니다.
# "당신은 {PROMPT_PERSONA}을 위한 개인 비서입니다" 문장에 삽입됩니다.
PROMPT_PERSONA = "30대 서울 1인 자취 직장인"

# 생활 정보 섹션의 타겟 독자를 지정합니다.
PROMPT_LIFESTYLE_FOCUS = "30대 서울 1인 자취 직장인"
```

예시:
- `"20대 대학원생"` → 논문·장학금·캠퍼스 관련 정보 위주
- `"40대 부산 거주 자영업자"` → 소상공인 지원 정책, 부산 지역 정보 위주
- `"육아 중인 30대 맞벌이 부부"` → 육아 정책, 아이 관련 혜택 위주

---

## Discord AI 비서 사용법

`ENABLE_DISCORD_BOT = True` 이고 `DISCORD_BOT_TOKEN` / `DISCORD_ASSISTANT_CHANNEL_ID` 가 설정되면 Discord 채팅으로 비서와 대화할 수 있습니다.

### 기본 대화

설정한 채널에 메시지를 보내면 Gemini 가 Gmail·Calendar 데이터를 참고해 답변합니다.

```
나: 오늘 일정 뭐 있어?
비서: 오늘 일정은 다음과 같습니다:
     • 14:00 — 팀 미팅 (Google Meet)
     • 18:30 — 헬스장

나: 오늘 받은 중요한 메일 있어?
비서: 네, 오후 2시에 A회사에서 계약서 관련 메일이 왔습니다. ...

나: 대화 기록 지워줘
비서: !초기화 명령어를 입력하세요.
```

대화 기록은 최근 10회 왕복(20개 메시지)까지 유지됩니다.
`!초기화` 를 입력하면 현재 채널의 대화 기록을 초기화합니다.

### 리마인더 예약

자연어로 알림을 예약하면 지정된 시각에 Discord 채널로 메시지가 전송됩니다.

#### 리마인더 등록

```
나: 내일 오후 2시에 우산 챙기라고 알려줘
비서: ✅ 리마인더 등록 완료!
     > 03월 24일 14:00 에 알려드릴게요: 우산 챙기세요!
     > ID: `a1b2c3d4`
```

다양한 표현을 자유롭게 사용할 수 있습니다.

| 입력 예시 | 등록 시각 |
|---|---|
| `내일 오전 9시에 약 먹으라고 알려줘` | 내일 09:00 |
| `오후 3시 30분에 회의 준비하라고 해줘` | 오늘 15:30 |
| `이번 주 금요일 저녁 7시에 약속 있다고 알려줘` | 이번 주 금요일 19:00 |
| `3월 31일 10시에 세금 신고 마감일이라고 알려줘` | 3월 31일 10:00 |

> 시각이 명시되지 않으면 해당 날짜의 오전 9시로 등록됩니다.

#### 리마인더 목록 조회

```
나: 등록된 알림 목록 보여줘
비서: 📋 등록된 리마인더

     • `a1b2c3d4` | 03월 24일(화) 14:00 | 우산 챙기세요!
     • `e5f6g7h8` | 03월 31일(화) 10:00 | 세금 신고 마감일이에요!

     > 취소하려면 `<내용> 알림 취소해줘` 또는 `<ID> 리마인더 취소해줘` 라고 말해주세요.
```

목록 조회는 "알림 뭐 있어", "예약된 리마인더 보여줘" 등 다양하게 말해도 됩니다.

#### 리마인더 취소

내용 키워드나 ID 로 취소할 수 있습니다.

```
# 내용으로 취소
나: 우산 알림 취소해줘
비서: 🗑️ 리마인더 `a1b2c3d4` 를 취소했습니다.

# ID 로 취소
나: a1b2c3d4 리마인더 취소해줘
비서: 🗑️ 리마인더 `a1b2c3d4` 를 취소했습니다.
```

#### Google Calendar 동기화 (옵션)

`user_config.py` 에서 `REMINDER_SYNC_TO_GOOGLE_CALENDAR = True` 로 설정하면, 리마인더를 등록할 때 Google Calendar(primary 캘린더) 에도 이벤트가 자동으로 생성됩니다.

- 스마트폰 캘린더 앱의 팝업 알림도 함께 받을 수 있습니다.
- 취소 시 Google Calendar 이벤트도 함께 삭제됩니다.
- **⚠️ 활성화 전 재인증 필요**: 기존 `token.json` 을 삭제하고 `python setup_auth.py` 를 다시 실행하세요.

---

## KakaoTalk 나에게 보내기 설정

브리핑을 KakaoTalk 으로도 받으려면 아래 절차로 설정합니다.

1. [Kakao Developers](https://developers.kakao.com) 에서 앱 생성
2. **제품 설정 → 카카오 로그인 → 일반** 에서 카카오 로그인 **사용 ON**
3. **제품 설정 → 카카오 로그인 → 동의항목** 에서 `카카오톡 메시지 전송` **활성화**
4. **앱 설정 → 앱 키** 에서 **REST API 키** 확인 → `.env` 의 `KAKAO_REST_API_KEY` 에 입력
5. **제품 설정 → 카카오 로그인 → 보안** 에서 Client Secret 확인 또는 생성 → `KAKAO_CLIENT_SECRET` 에 입력
6. **제품 설정 → 카카오 로그인 → Redirect URI** 등록 (예: `https://example.com/oauth`)
7. 아래 URL 을 브라우저에서 직접 열기 (YOUR_APP_KEY, YOUR_REDIRECT_URI 를 실제 값으로 교체)

   ```
   https://kauth.kakao.com/oauth/authorize?client_id=YOUR_APP_KEY&redirect_uri=YOUR_REDIRECT_URI&response_type=code
   ```

8. 리다이렉트된 주소창의 `code=...` 값을 복사
9. 아래 curl 명령으로 토큰 발급 (code, client_id, redirect_uri, client_secret 을 실제 값으로 교체)

   ```powershell
   curl -X POST https://kauth.kakao.com/oauth/token `
     -d "grant_type=authorization_code" `
     -d "client_id=YOUR_APP_KEY" `
     -d "redirect_uri=YOUR_REDIRECT_URI" `
     -d "code=YOUR_CODE" `
     -d "client_secret=YOUR_CLIENT_SECRET"
   ```

10. 응답의 `refresh_token` 값을 `.env` 의 `KAKAO_REFRESH_TOKEN` 에 입력

> **참고**
> - Redirect URI 는 등록값과 요청값이 완전히 일치해야 합니다.
> - `https://example.com/oauth` 같은 임시 URI 도 사용 가능합니다. 브라우저가 "페이지를 찾을 수 없음"으로 이동해도 주소창의 `code=` 값만 있으면 됩니다.
> - Kakao 를 사용하지 않으면 `user_config.py` 에서 `ENABLE_KAKAO = False` 로 설정하면 됩니다.

---

## 실행 방법

### Docker Compose (권장)

가장 간단한 실행 방법입니다. Docker Desktop 이 실행 중이어야 합니다.

```powershell
# 최초 실행 또는 코드/의존성 변경 후
docker compose up -d --build

# 이후 재시작
docker compose up -d

# 로그 확인
docker compose logs -f

# 중지
docker compose down
```

정상 시작 시 아래와 같은 로그가 출력됩니다.

```
비서 서비스 시작
아침 브리핑   : 매일 10:00 KST
저녁 브리핑   : 매일 18:10 KST
Gmail 확인    : 300초마다
캘린더 확인   : 60초마다
AI 비서 봇    : Discord 채널 ID ...
```

Docker Compose 는 아래 파일을 컨테이너에 마운트합니다.

| 로컬 경로 | 역할 |
|---|---|
| `./credentials.json` | Google OAuth 앱 자격증명 (읽기 전용) |
| `./token.json` | Google 액세스/리프레시 토큰 |
| `./data/` | Gmail·Calendar·리마인더 상태 파일 영속화 |

컨테이너를 재생성해도 `token.json` 과 `data/` 는 로컬에 유지됩니다.

### 로컬 Python 실행

```powershell
# 가상환경 생성 및 활성화
py -3.10 -m venv .secretary
.\.secretary\Scripts\Activate.ps1

# 패키지 설치
pip install -r requirements.txt

# Google 최초 인증
python setup_auth.py

# 실행
python main.py
```

---

## 문제 해결

### `token.json` 관련 오류

```
RuntimeError: 유효한 인증 토큰이 없습니다.
```

조치: `token.json` 을 삭제한 뒤 다시 생성합니다.

```powershell
python setup_auth.py
```

### Discord 봇이 시작되지 않음

확인 항목:

- `.env` 의 `DISCORD_BOT_TOKEN` 이 올바른지
- `.env` 의 `DISCORD_ASSISTANT_CHANNEL_ID` 가 숫자 ID 인지 (웹훅 URL 이 아님)
- 봇이 서버에 초대되어 있는지
- **Discord Developer Portal → Bot → MESSAGE CONTENT INTENT** 가 켜져 있는지

### 리마인더가 재시작 후 사라짐

`data/` 폴더가 Docker 볼륨으로 마운트되어 있는지 확인합니다.
`docker-compose.yml` 에 아래 줄이 있어야 합니다.

```yaml
volumes:
  - ./data:/app/data
```

### Google Calendar 동기화가 안 됨

`REMINDER_SYNC_TO_GOOGLE_CALENDAR = True` 로 설정했을 때:

1. 기존 `token.json` 을 삭제합니다.
2. `python setup_auth.py` 를 다시 실행해 Calendar 쓰기 권한을 포함한 토큰을 새로 발급합니다.

### Kakao 전송이 안 됨

확인 항목:

- `KAKAO_REST_API_KEY`, `KAKAO_REFRESH_TOKEN` 이 올바른지
- Kakao Developers 에서 **카카오 로그인 사용 ON** 여부
- **카카오톡 메시지 전송** 동의항목 활성화 여부
- Redirect URI 등록값과 토큰 발급 때 사용한 URI 가 완전히 일치하는지

### Docker 를 쓰는데 알림이 안 옴

```powershell
docker compose logs -f
```

로그에서 오류 메시지를 확인합니다. 주요 원인:

- 스케줄 시각이 아직 안 됨
- 웹훅 URL 또는 봇 토큰 오류
- Google 인증 만료

---

## 동작 구조

```
메인 스레드
└── Discord 봇 이벤트 루프 (blocking)
      ├── 메시지 수신 → 리마인더 인텐트 감지
      │     ├── 리마인더 요청 → APScheduler job 등록 → 지정 시각에 Discord 채널로 전송
      │     └── 일반 질문 → Gemini (Gmail + Calendar 컨텍스트) → 답변
      └── on_ready → APScheduler 에 저장된 리마인더 복원

백그라운드 스레드 (APScheduler)
├── 아침/저녁 브리핑 (CronTrigger)
│     └── Gemini + Google Search → Discord 웹훅 + KakaoTalk 병렬 전송
├── 오늘 일정 요약 (CronTrigger) → Discord 웹훅
├── Gmail 모니터 (IntervalTrigger, 5분) → 신규 메일 감지 → Discord 웹훅
├── 캘린더 리마인더 (IntervalTrigger, 60초) → 30분/5분 전 알림 → Discord 웹훅
└── 사용자 리마인더 (DateTrigger, 1회성) → Discord 채널 메시지
```

---

## 보안 주의 사항

`.env`, `credentials.json`, `token.json` 에는 민감한 비밀값이 포함됩니다.

- **절대 공개 저장소에 올리지 마세요.** `.gitignore` 에 아래 항목이 있는지 확인하세요.

  ```gitignore
  .env
  credentials.json
  token.json
  data/
  ```

- 웹훅 URL, 봇 토큰, API 키가 노출됐다면 즉시 재발급하세요.
- `token.json` 은 Google 계정에 대한 액세스 토큰입니다. 외부에 공유하지 마세요.
