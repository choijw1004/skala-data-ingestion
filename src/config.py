"""파이프라인 전역 설정 모듈.

수집 대상 API 엔드포인트, 저장 경로, HTTP 옵션 등
여러 모듈에서 공통으로 참조하는 상수를 한곳에 모아 관리한다.
값을 바꿀 일이 생겨도 이 파일만 수정하면 되도록 분리했다.
"""

from pathlib import Path

# 프로젝트 루트 (= 이 파일의 상위의 상위 디렉터리)
BASE_DIR = Path(__file__).resolve().parent.parent

# 수집 결과물(CSV/Parquet)이 저장될 디렉터리
DATA_DIR = BASE_DIR / "data"

# 수집 대상 3개 API 엔드포인트
# 1) Open-Meteo : 서울 3일치 시간대별 기온 / 강수확률
WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=37.5665&longitude=126.9780"
    "&hourly=temperature_2m,precipitation_probability"
    "&forecast_days=3&timezone=Asia/Seoul"
)

# 2) Countries.dev : 한국(KOR) 국가 기본 정보
COUNTRY_URL = "https://countries.dev/alpha/KOR"

# 3) ip-api : 특정 IP(8.8.8.8) 기반 지역 정보
IP_URL = "http://ip-api.com/json/8.8.8.8"

# HTTP 요청 타임아웃(초). 무한 대기를 막기 위해 반드시 지정한다.
HTTP_TIMEOUT = 10.0

# 일시적 네트워크 오류에 대비한 재시도 횟수
MAX_RETRIES = 3
