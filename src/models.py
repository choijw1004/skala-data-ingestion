"""Pydantic v2 기반 스키마 검증 모델 정의.

수집한 원본 JSON은 필드 누락/타입 불일치/비정상 범위 값이 섞여 있을 수 있다.
여기서 정의한 모델을 통과한 레코드만 저장 단계로 넘어가며,
검증에 실패한 레코드는 ValidationError로 걸러져 상위에서 예외 처리된다.

각 모델은 3개 API에 1:1로 대응한다.
  - WeatherRecord : Open-Meteo   (시간대별 기온·강수확률)
  - CountryRecord : Countries.dev (국가 기본 정보)
  - IpRecord      : ip-api        (IP 기반 지역 정보)
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictBase(BaseModel):
    """프로젝트 공통 베이스 모델.

    - extra="forbid" : 정의하지 않은 필드가 들어오면 오류로 처리(오탈자 조기 발견)
    - str_strip_whitespace : 문자열 앞뒤 공백 자동 제거
    - validate_assignment  : 객체 생성 후 속성 재할당 시에도 검증 수행
    """

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )


class WeatherRecord(StrictBase):
    """Open-Meteo 시간대별 예보 1건 (1시간 단위 레코드)."""

    # 예보 시각. "2026-08-03T00:00" 형태의 ISO8601 문자열을 datetime으로 파싱한다.
    time: datetime

    # 지구상 기온의 물리적 상·하한을 범위 제약으로 지정
    temperature_2m: float = Field(ge=-90.0, le=60.0, description="기온(°C)")

    # 확률이므로 0~100 범위를 벗어날 수 없다.
    precipitation_probability: int = Field(ge=0, le=100, description="강수확률(%)")

    @field_validator("time")
    @classmethod
    def _reject_naive_far_past(cls, v: datetime) -> datetime:
        """예보 데이터가 지나치게 과거 시점이면 잘못된 응답으로 간주한다."""
        if v.year < 2000:
            raise ValueError("예보 시각이 비정상적으로 과거입니다.")
        return v


class CountryRecord(StrictBase):
    """Countries.dev 국가 정보 1건."""

    # ISO 3166-1 alpha-3 코드는 반드시 대문자 3글자
    alpha3Code: str = Field(min_length=3, max_length=3)
    name: str = Field(min_length=1)
    capital: str = Field(min_length=1)
    region: str = Field(min_length=1)

    # 인구는 음수가 될 수 없다.
    population: int = Field(ge=0)

    # 국토 면적(km^2). 0보다 커야 한다.
    area: float = Field(gt=0)

    # 지니계수는 0~100 범위 지표
    gini: float = Field(ge=0.0, le=100.0)

    @field_validator("alpha3Code")
    @classmethod
    def _must_be_upper_alpha(cls, v: str) -> str:
        """alpha3Code가 영문 대문자로만 구성되었는지 확인한다."""
        if not v.isalpha() or not v.isupper():
            raise ValueError("alpha3Code는 영문 대문자 3글자여야 합니다.")
        return v


class IpRecord(StrictBase):
    """ip-api IP 조회 결과 1건."""

    # ip-api는 실패 시 status="fail"을 반환하므로 성공 여부를 필드로 검증한다.
    status: str
    query: str = Field(min_length=7, description="조회 대상 IP")
    country: str = Field(min_length=1)
    countryCode: str = Field(min_length=2, max_length=2)
    city: str = Field(min_length=1)

    # 위경도의 유효 범위
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)

    timezone: str = Field(min_length=1)
    isp: str = Field(min_length=1)

    @field_validator("status")
    @classmethod
    def _must_be_success(cls, v: str) -> str:
        """status가 success가 아니면 조회 실패 응답이므로 검증을 통과시키지 않는다."""
        if v != "success":
            raise ValueError(f"ip-api 조회 실패 응답입니다: status={v}")
        return v
