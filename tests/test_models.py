"""스키마 검증 테스트.

정상 값은 통과, 타입/범위/규칙 위반 값은 ValidationError 발생을 확인.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.models import CountryRecord, IpRecord, WeatherRecord
from src.validate import parse_ip, parse_weather

# --- WeatherRecord ---


def test_weather_record_valid() -> None:
    record = WeatherRecord(
        time="2026-08-03T00:00",
        temperature_2m=27.5,
        precipitation_probability=30,
    )
    assert record.temperature_2m == 27.5
    # 문자열로 투입했지만 datetime으로 변환된 상태여야 함
    assert record.time.year == 2026


@pytest.mark.parametrize(
    "field, value",
    [
        ("precipitation_probability", 150),
        ("precipitation_probability", -1),
        ("temperature_2m", 999.0),
    ],
)
def test_weather_record_out_of_range(field: str, value: object) -> None:
    """범위 밖 값은 필터링."""
    payload = {
        "time": "2026-08-03T00:00",
        "temperature_2m": 27.5,
        "precipitation_probability": 30,
    }
    payload[field] = value
    with pytest.raises(ValidationError):
        WeatherRecord(**payload)


def test_weather_record_wrong_type() -> None:
    """숫자로 변환 불가한 문자열은 타입 오류."""
    with pytest.raises(ValidationError):
        WeatherRecord(
            time="2026-08-03T00:00",
            temperature_2m="매우 더움",
            precipitation_probability=30,
        )


def test_weather_record_extra_field_forbidden() -> None:
    """extra='forbid'이므로 미정의 필드 유입 시 예외."""
    with pytest.raises(ValidationError):
        WeatherRecord(
            time="2026-08-03T00:00",
            temperature_2m=27.5,
            precipitation_probability=30,
            unexpected="oops",
        )


# --- CountryRecord ---


def test_country_record_valid() -> None:
    record = CountryRecord(
        alpha3Code="KOR",
        name="Korea (Republic of)",
        capital="Seoul",
        region="Asia",
        population=51780579,
        area=100210,
        gini=31.4,
    )
    assert record.alpha3Code == "KOR"
    assert record.population > 0


def test_country_record_negative_population() -> None:
    with pytest.raises(ValidationError):
        CountryRecord(
            alpha3Code="KOR",
            name="Korea",
            capital="Seoul",
            region="Asia",
            population=-1,
            area=100210,
            gini=31.4,
        )


def test_country_record_invalid_alpha3() -> None:
    """길이는 3이지만 숫자 혼입. 커스텀 validator가 차단해야 함."""
    with pytest.raises(ValidationError):
        CountryRecord(
            alpha3Code="ko1",
            name="Korea",
            capital="Seoul",
            region="Asia",
            population=100,
            area=100210,
            gini=31.4,
        )


# --- IpRecord ---


def test_ip_record_fail_status_rejected() -> None:
    """ip-api는 실패해도 200 응답이므로 status로 판별 필요."""
    with pytest.raises(ValidationError):
        IpRecord(
            status="fail",
            query="8.8.8.8",
            country="United States",
            countryCode="US",
            city="Ashburn",
            lat=39.03,
            lon=-77.5,
            timezone="America/New_York",
            isp="Google LLC",
        )


def test_ip_record_latitude_out_of_range() -> None:
    with pytest.raises(ValidationError):
        IpRecord(
            status="success",
            query="8.8.8.8",
            country="United States",
            countryCode="US",
            city="Ashburn",
            lat=123.0,
            lon=-77.5,
            timezone="America/New_York",
            isp="Google LLC",
        )


# --- parse_* 의 실패 처리 ---


def test_parse_weather_partial_failure() -> None:
    """1건이 손상돼도 나머지는 유지."""
    raw = {
        "hourly": {
            "time": ["2026-08-03T00:00", "2026-08-03T01:00"],
            "temperature_2m": [27.5, 26.8],
            "precipitation_probability": [30, 500],  # 두 번째가 범위 초과
        }
    }
    records, failures = parse_weather(raw)
    assert len(records) == 1
    assert len(failures) == 1


def test_parse_weather_length_mismatch() -> None:
    """배열 길이 불일치는 행이 아닌 응답 문제이므로 즉시 예외."""
    raw = {
        "hourly": {
            "time": ["2026-08-03T00:00", "2026-08-03T01:00"],
            "temperature_2m": [27.5],
            "precipitation_probability": [30],
        }
    }
    with pytest.raises(ValueError):
        parse_weather(raw)


def test_parse_ip_returns_failure_on_bad_payload() -> None:
    """필드가 비어도 예외 대신 실패 목록으로 반환."""
    records, failures = parse_ip({"status": "success"})
    assert records == []
    assert len(failures) == 1
