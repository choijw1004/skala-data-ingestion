"""원본 JSON -> 필요한 필드 추출 -> Pydantic 모델 검증 단계.

각 parse_* 함수는 "검증 통과 레코드 리스트"와 "실패 내역 리스트"를 함께 반환한다.
한 건이 실패해도 파이프라인 전체가 멈추지 않도록 레코드 단위로 예외를 처리한다.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from src.models import CountryRecord, IpRecord, WeatherRecord

# (실패한 원본 데이터, 오류 메시지) 형태의 실패 내역
FailureList = list[tuple[dict[str, Any], str]]


def parse_weather(raw: dict[str, Any]) -> tuple[list[WeatherRecord], FailureList]:
    """Open-Meteo 응답의 hourly 배열을 시간 단위 레코드로 평탄화(flatten)한다.

    원본은 {"hourly": {"time": [...], "temperature_2m": [...], ...}} 형태의
    '컬럼 지향' 구조이므로, 표 형태 저장을 위해 '행 지향'으로 변환한다.
    """
    records: list[WeatherRecord] = []
    failures: FailureList = []

    hourly = raw.get("hourly", {})
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [])
    probs = hourly.get("precipitation_probability", [])

    # 세 배열의 길이가 다르면 응답 자체가 손상된 것으로 판단한다.
    if not (len(times) == len(temps) == len(probs)):
        raise ValueError("Open-Meteo hourly 배열 길이가 서로 일치하지 않습니다.")

    for t, temp, prob in zip(times, temps, probs, strict=True):
        item = {
            "time": t,
            "temperature_2m": temp,
            "precipitation_probability": prob,
        }
        try:
            records.append(WeatherRecord(**item))
        except ValidationError as exc:
            # 레코드 단위 실패는 수집을 중단시키지 않고 기록만 남긴다.
            failures.append((item, str(exc)))

    return records, failures


def parse_country(raw: dict[str, Any]) -> tuple[list[CountryRecord], FailureList]:
    """Countries.dev 응답에서 필요한 필드만 골라 검증한다."""
    item = {
        "alpha3Code": raw.get("alpha3Code"),
        "name": raw.get("name"),
        "capital": raw.get("capital"),
        "region": raw.get("region"),
        "population": raw.get("population"),
        "area": raw.get("area"),
        "gini": raw.get("gini"),
    }
    try:
        return [CountryRecord(**item)], []
    except ValidationError as exc:
        return [], [(item, str(exc))]


def parse_ip(raw: dict[str, Any]) -> tuple[list[IpRecord], FailureList]:
    """ip-api 응답에서 필요한 필드만 골라 검증한다."""
    item = {
        "status": raw.get("status"),
        "query": raw.get("query"),
        "country": raw.get("country"),
        "countryCode": raw.get("countryCode"),
        "city": raw.get("city"),
        "lat": raw.get("lat"),
        "lon": raw.get("lon"),
        "timezone": raw.get("timezone"),
        "isp": raw.get("isp"),
    }
    try:
        return [IpRecord(**item)], []
    except ValidationError as exc:
        return [], [(item, str(exc))]
