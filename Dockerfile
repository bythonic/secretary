FROM python:3.10-slim

WORKDIR /app

# 시스템 의존성
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*

# 패키지 먼저 설치 (레이어 캐시 활용)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 소스 복사
COPY . .

# 상태 저장 디렉토리 생성
RUN mkdir -p data

CMD ["python", "-u", "main.py"]
