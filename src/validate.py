"""원본 JSON에서 필요한 필드만 추출해 모델에 투입하는 단계.

한 건이 깨졌다고 나머지까지 버릴 수는 없으므로
parse_* 는 (통과 레코드, 실패 내역)을 함께 반환.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from src.models import CountryRecord, IpRecord, WeatherRecord

# (실패한 원본, 오류 메시지)
FailureList = list[tuple[dict[str, Any], str]]


def parse_weather(raw: dict[str, Any]) -> tuple[list[WeatherRecord], FailureList]:
    """Open-Meteo hourly를 시간 단위 행으로 평탄화.

    응답이 {"time": [...], "temperature_2m": [...]} 처럼 컬럼별 배열이라
    표로 저장하려면 행 단위로 전환 필요.
    """
    records: list[WeatherRecord] = []
    failures: FailureList = []

    hourly = raw.get("hourly", {})
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [])
    probs = hourly.get("precipitation_probability", [])

    # 길이 불일치는 특정 행의 문제가 아니라 응답 자체의 손상이므로 즉시 중단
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
            # 72건 중 1건 때문에 전체 폐기하지 않도록 기록만 남기고 진행
            failures.append((item, str(exc)))

    return records, failures


def parse_country(raw: dict[str, Any]) -> tuple[list[CountryRecord], FailureList]:
    """Countries.dev 응답에서 필요한 필드만 선별해 검증."""
    # 응답에 borders, flags 등 미사용 필드가 다수 존재.
    # extra="forbid"라 통째로 넘기면 예외 발생하므로 필요한 것만 추출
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
    """ip-api 응답에서 필요한 필드만 선별해 검증."""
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
