"""Pydantic v2 스키마 검증 테스트.

정상 데이터는 통과하고, 타입/범위/규칙을 위반한 데이터는
ValidationError가 발생하는지를 확인한다.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.models import CountryRecord, IpRecord, WeatherRecord
from src.validate import parse_ip, parse_weather

# ----------------------------------------------------------------------
# WeatherRecord
# ----------------------------------------------------------------------


def test_weather_record_valid() -> None:
    """정상 값은 검증을 통과하고 time이 datetime으로 파싱된다."""
    record = WeatherRecord(
        time="2026-08-03T00:00",
        temperature_2m=27.5,
        precipitation_probability=30,
    )
    assert record.temperature_2m == 27.5
    assert record.time.year == 2026


@pytest.mark.parametrize(
    "field, value",
    [
        ("precipitation_probability", 150),  # 상한(100) 초과
        ("precipitation_probability", -1),  # 하한(0) 미만
        ("temperature_2m", 999.0),  # 물리적 상한 초과
    ],
)
def test_weather_record_out_of_range(field: str, value: object) -> None:
    """범위를 벗어난 값은 ValidationError가 발생한다."""
    payload = {
        "time": "2026-08-03T00:00",
        "temperature_2m": 27.5,
        "precipitation_probability": 30,
    }
    payload[field] = value
    with pytest.raises(ValidationError):
        WeatherRecord(**payload)


def test_weather_record_wrong_type() -> None:
    """숫자로 변환할 수 없는 문자열은 타입 오류로 걸러진다."""
    with pytest.raises(ValidationError):
        WeatherRecord(
            time="2026-08-03T00:00",
            temperature_2m="매우 더움",
            precipitation_probability=30,
        )


def test_weather_record_extra_field_forbidden() -> None:
    """모델에 정의되지 않은 필드가 있으면 오류로 처리된다(extra='forbid')."""
    with pytest.raises(ValidationError):
        WeatherRecord(
            time="2026-08-03T00:00",
            temperature_2m=27.5,
            precipitation_probability=30,
            unexpected="oops",
        )


# ----------------------------------------------------------------------
# CountryRecord
# ----------------------------------------------------------------------


def test_country_record_valid() -> None:
    """Countries.dev 응답 형태의 정상 데이터가 통과하는지 확인한다."""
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
    """인구가 음수면 ValidationError가 발생한다."""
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
    """alpha3Code 커스텀 validator(대문자 3글자)가 동작하는지 확인한다."""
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


# ----------------------------------------------------------------------
# IpRecord
# ----------------------------------------------------------------------


def test_ip_record_fail_status_rejected() -> None:
    """ip-api가 status='fail'을 반환하면 검증을 통과하지 못한다."""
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
    """위도가 유효 범위(-90~90)를 벗어나면 오류가 발생한다."""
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


# ----------------------------------------------------------------------
# parse_* (레코드 단위 예외 처리)
# ----------------------------------------------------------------------


def test_parse_weather_partial_failure() -> None:
    """일부 레코드가 깨져도 나머지는 정상 수집되고 실패 내역이 반환된다."""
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
    """hourly 배열 길이가 다르면 구조 오류로 ValueError를 발생시킨다."""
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
    """필수 필드가 누락되면 예외를 던지지 않고 실패 내역으로 반환한다."""
    records, failures = parse_ip({"status": "success"})
    assert records == []
    assert len(failures) == 1
