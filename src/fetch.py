"""httpx 비동기 클라이언트 기반 3개 API 수집.

동시 수집이 실제로 빠른지 확인하기 위해 순차 버전도 함께 제공.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from src.config import COUNTRY_URL, HTTP_TIMEOUT, IP_URL, MAX_RETRIES, WEATHER_URL

# (별칭, URL) 목록. 동시/순차가 같은 대상을 봐야 비교가 성립하므로 공유
TARGETS = [
    ("weather", WEATHER_URL),
    ("country", COUNTRY_URL),
    ("ip", IP_URL),
]


async def fetch_json(
    client: httpx.AsyncClient,
    name: str,
    url: str,
) -> dict[str, Any]:
    """엔드포인트 하나를 호출해 JSON 반환.

    실패 시 0.5초부터 두 배씩 늘려가며 MAX_RETRIES회까지 재시도.

    Args:
        client: 커넥션 풀 공유를 위해 외부에서 생성해 넘긴 클라이언트
        name: 로그용 API 별칭
        url: 호출 대상

    Returns:
        파싱된 JSON

    Raises:
        httpx.HTTPError: 재시도를 모두 소진한 경우
    """
    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        started = time.perf_counter()
        try:
            response = await client.get(url)
            response.raise_for_status()
            elapsed = time.perf_counter() - started
            print(f"  [OK] {name:<8} status={response.status_code} {elapsed:.3f}s")
            return response.json()
        except httpx.HTTPError as exc:
            last_error = exc
            print(f"  [RETRY {attempt}/{MAX_RETRIES}] {name}: {exc!r}")
            # 0.5 -> 1 -> 2초. 서버가 잠깐 흔들린 경우를 노린 백오프
            await asyncio.sleep(0.5 * (2 ** (attempt - 1)))

    # 어느 API가 왜 죽었는지 추적할 수 있도록 마지막 예외를 메시지에 포함
    raise httpx.HTTPError(f"{name} 수집 실패: {last_error!r}")


async def fetch_all_concurrent() -> tuple[dict[str, Any], float]:
    """3개 API를 gather로 동시 수집.

    Returns:
        (별칭 -> 원본 JSON, 총 소요 시간(초))
    """
    started = time.perf_counter()

    # 클라이언트를 하나만 만들어 세 요청이 커넥션 풀을 공유하도록 구성
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        results = await asyncio.gather(
            *(fetch_json(client, name, url) for name, url in TARGETS)
        )
    elapsed = time.perf_counter() - started

    # gather는 완료 순서가 아니라 인자 순서대로 결과를 반환하므로 zip 매핑이 안전
    # strict=True는 길이가 어긋날 때 조용히 잘리는 대신 예외 발생
    return {name: data for (name, _), data in zip(TARGETS, results, strict=True)}, elapsed


async def fetch_all_sequential() -> float:
    """같은 API를 하나씩 순서대로 호출하고 소요 시간만 반환. 비교용."""
    started = time.perf_counter()

    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        for name, url in TARGETS:
            # 루프 안에서 await를 걸어 앞 요청 완료 후 다음 요청 시작
            await fetch_json(client, name, url)

    return time.perf_counter() - started
