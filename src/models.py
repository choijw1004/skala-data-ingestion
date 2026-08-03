"""Pydantic v2 기반 스키마 검증 모델 정의."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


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
