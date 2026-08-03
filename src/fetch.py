"""asyncio + httpx 기반 비동기 수집 모듈.

3개 API를 asyncio.gather()로 동시에 호출한다.
순차 호출 대비 소요 시간을 비교할 수 있도록 fetch_all_sequential()도 함께 제공한다.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from src.config import COUNTRY_URL, HTTP_TIMEOUT, IP_URL, MAX_RETRIES, WEATHER_URL


async def fetch_json(
    client: httpx.AsyncClient,
    name: str,
    url: str,
) -> dict[str, Any]:
    """단일 엔드포인트를 호출해 JSON을 반환한다.

    일시적인 네트워크 오류/타임아웃에 대비해 지수 백오프로 최대 MAX_RETRIES회 재시도한다.

    Args:
        client: 재사용 가능한 httpx 비동기 클라이언트(커넥션 풀 공유)
        name: 로그 출력을 위한 API 별칭
        url: 호출할 엔드포인트

    Returns:
        파싱된 JSON 딕셔너리

    Raises:
        httpx.HTTPError: 재시도를 모두 소진하고도 실패한 경우
    """
    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        started = time.perf_counter()
        try:
            response = await client.get(url)
            # 4xx/5xx 응답이면 예외를 발생시켜 재시도 로직으로 보낸다.
            response.raise_for_status()
            elapsed = time.perf_counter() - started
            print(f"  [OK] {name:<8} status={response.status_code} {elapsed:.3f}s")
            return response.json()
        except httpx.HTTPError as exc:
            last_error = exc
            print(f"  [RETRY {attempt}/{MAX_RETRIES}] {name}: {exc!r}")
            # 지수 백오프: 0.5s -> 1.0s -> 2.0s
            await asyncio.sleep(0.5 * (2 ** (attempt - 1)))

    # 모든 재시도가 실패하면 마지막 예외를 그대로 올려보낸다.
    raise httpx.HTTPError(f"{name} 수집 실패: {last_error!r}")


async def fetch_all_concurrent() -> tuple[dict[str, Any], float]:
    """3개 API를 asyncio.gather()로 동시에 수집한다.

    Returns:
        (API 별칭 -> 원본 JSON 딕셔너리, 총 소요 시간(초))
    """
    targets = [
        ("weather", WEATHER_URL),
        ("country", COUNTRY_URL),
        ("ip", IP_URL),
    ]

    started = time.perf_counter()
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        # gather로 3개 코루틴을 한 번에 스케줄링 -> 네트워크 대기 시간이 겹쳐진다.
        results = await asyncio.gather(
            *(fetch_json(client, name, url) for name, url in targets)
        )
    elapsed = time.perf_counter() - started

    # 요청 순서와 gather 결과 순서는 동일하므로 zip으로 안전하게 매핑한다.
    return {name: data for (name, _), data in zip(targets, results, strict=True)}, elapsed


async def fetch_all_sequential() -> float:
    """비교용 순차 수집. 소요 시간(초)만 반환한다.

    동시 수집의 효과를 수치로 보여주기 위한 벤치마크 목적의 함수다.
    """
    targets = [
        ("weather", WEATHER_URL),
        ("country", COUNTRY_URL),
        ("ip", IP_URL),
    ]

    started = time.perf_counter()
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        for name, url in targets:
            # await를 하나씩 걸기 때문에 앞 요청이 끝나야 다음 요청이 시작된다.
            await fetch_json(client, name, url)
    return time.perf_counter() - started
