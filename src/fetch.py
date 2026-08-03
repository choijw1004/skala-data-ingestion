"""asyncio + httpx 기반 비동기 수집 모듈."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from src.config import HTTP_TIMEOUT, MAX_RETRIES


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


async def fetch_one(name: str, url: str) -> dict[str, Any]:
    """클라이언트 생성부터 수집까지 단독으로 수행한다(동작 확인용)."""
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        return await fetch_json(client, name, url)
