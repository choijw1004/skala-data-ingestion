"""수집 JSON 검증용 Pydantic v2 모델.

API 응답은 언제든 필드 누락·이상값이 섞일 수 있으므로
여기를 통과한 레코드만 저장 단계로 전달.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictBase(BaseModel):
    """세 모델이 공유하는 설정.

    핵심은 extra="forbid". 기본값(ignore)이면 필드명을 잘못 적어도
    조용히 무시돼 나중에 빈 컬럼을 보고서야 인지하게 됨.
    """

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )


class WeatherRecord(StrictBase):
    """Open-Meteo 예보 1시간치."""

    # "2026-08-03T00:00" 형태로 수신. Pydantic이 datetime으로 자동 변환
    time: datetime

    # 지구에서 관측된 적 없는 값이면 응답 손상으로 간주
    temperature_2m: float = Field(ge=-90.0, le=60.0, description="기온(°C)")

    # 확률이므로 0~100 밖은 불가
    precipitation_probability: int = Field(ge=0, le=100, description="강수확률(%)")

    @field_validator("time")
    @classmethod
    def _reject_far_past(cls, v: datetime) -> datetime:
        # 예보인데 과거 시각이면 파싱 오류
        if v.year < 2000:
            raise ValueError("예보 시각이 비정상적으로 과거입니다.")
        return v


class CountryRecord(StrictBase):
    """Countries.dev 국가 정보."""

    alpha3Code: str = Field(min_length=3, max_length=3)
    name: str = Field(min_length=1)
    capital: str = Field(min_length=1)
    region: str = Field(min_length=1)
    population: int = Field(ge=0)
    area: float = Field(gt=0)

    # 지니계수는 0~100 지표 (자료에 따라 0~1로 쓰는 곳도 있어 주의)
    gini: float = Field(ge=0.0, le=100.0)

    @field_validator("alpha3Code")
    @classmethod
    def _must_be_upper_alpha(cls, v: str) -> str:
        # 길이 제약만으로는 "ko1" 같은 값이 통과하므로 별도 차단
        if not v.isalpha() or not v.isupper():
            raise ValueError("alpha3Code는 영문 대문자 3글자여야 합니다.")
        return v


class IpRecord(StrictBase):
    """ip-api 조회 결과."""

    status: str
    query: str = Field(min_length=7, description="조회 대상 IP")
    country: str = Field(min_length=1)
    countryCode: str = Field(min_length=2, max_length=2)
    city: str = Field(min_length=1)
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    timezone: str = Field(min_length=1)
    isp: str = Field(min_length=1)

    @field_validator("status")
    @classmethod
    def _must_be_success(cls, v: str) -> str:
        # ip-api는 실패해도 HTTP 200 + status="fail"로 응답.
        # raise_for_status로는 못 걸러 여기서 확인
        if v != "success":
            raise ValueError(f"ip-api 조회 실패 응답입니다: status={v}")
        return v
