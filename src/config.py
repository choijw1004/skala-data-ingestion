"""엔드포인트, 경로, HTTP 옵션 등 공통 상수."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# 서울(37.5665, 126.9780) 3일치 시간대별 기온·강수확률
# timezone 지정 필수. 생략 시 UTC 기준이라 하루 밀림
WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=37.5665&longitude=126.9780"
    "&hourly=temperature_2m,precipitation_probability"
    "&forecast_days=3&timezone=Asia/Seoul"
)

COUNTRY_URL = "https://countries.dev/alpha/KOR"

# ip-api 무료 플랜은 https를 지원하지 않아 http로 호출
IP_URL = "http://ip-api.com/json/8.8.8.8"

# httpx 기본값은 5초. Open-Meteo가 1초 넘게 걸릴 때가 있어 여유 확보
HTTP_TIMEOUT = 10.0
MAX_RETRIES = 3
