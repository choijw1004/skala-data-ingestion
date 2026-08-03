"""asyncio + httpx 기반 비동기 수집 모듈."""

from __future__ import annotations

import time
from typing import Any

import httpx

from src.config import HTTP_TIMEOUT


async def fetch_json(
    client: httpx.AsyncClient,
    name: str,
    url: str,
) -> dict[str, Any]:
    """단일 엔드포인트를 호출해 JSON을 반환한다.

    Args:
        client: 재사용 가능한 httpx 비동기 클라이언트(커넥션 풀 공유)
        name: 로그 출력을 위한 API 별칭
        url: 호출할 엔드포인트

    Returns:
        파싱된 JSON 딕셔너리

    Raises:
        httpx.HTTPStatusError: 응답이 4xx/5xx인 경우
    """
    started = time.perf_counter()

    response = await client.get(url)
    # 4xx/5xx 응답이면 예외를 발생시켜 호출 측에서 처리하도록 한다.
    response.raise_for_status()

    elapsed = time.perf_counter() - started
    print(f"  [OK] {name:<8} status={response.status_code} {elapsed:.3f}s")

    return response.json()


async def fetch_one(name: str, url: str) -> dict[str, Any]:
    """클라이언트 생성부터 수집까지 단독으로 수행한다(동작 확인용)."""
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        return await fetch_json(client, name, url)
