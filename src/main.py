"""파이프라인 실행 진입점.

수집 -> 검증 -> 저장/비교 순으로 진행.
실행: python -m src.main
"""

from __future__ import annotations

import asyncio
import sys

import pandas as pd
from pydantic import BaseModel

from src.fetch import fetch_all_concurrent, fetch_all_sequential
from src.storage import (
    BenchmarkResult,
    print_benchmark_table,
    records_to_dataframe,
    save_and_benchmark,
)
from src.validate import parse_country, parse_ip, parse_weather


def _section(title: str) -> None:
    """단계 구분선."""
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


async def run() -> int:
    """파이프라인 전체 실행 후 종료 코드 반환."""

    # 1. 동시 수집
    _section("[1] 비동기 동시 수집 (asyncio.gather)")
    try:
        raw_data, concurrent_sec = await fetch_all_concurrent()
    except Exception as exc:
        # 재시도까지 모두 실패한 상황이라 이후 단계 진행 불가
        print(f"[FATAL] 수집 실패: {exc!r}", file=sys.stderr)
        return 1
    print(f"-> 동시 수집 완료: {concurrent_sec:.3f}s")

    # 2. 같은 API를 순차로 다시 받아 비교
    _section("[2] 순차 수집 비교")
    sequential_sec = await fetch_all_sequential()
    print(f"-> 순차 수집 완료: {sequential_sec:.3f}s")
    print(
        f"-> 동시 {concurrent_sec:.3f}s vs 순차 {sequential_sec:.3f}s "
        f"(약 {sequential_sec / concurrent_sec:.2f}배 단축)"
    )

    # 3. 스키마 검증
    _section("[3] Pydantic v2 스키마 검증")
    validated: dict[str, list[BaseModel]] = {}
    total_failures = 0

    parsers = {
        "weather": (parse_weather, raw_data["weather"]),
        "country": (parse_country, raw_data["country"]),
        "ip": (parse_ip, raw_data["ip"]),
    }

    for name, (parser, raw) in parsers.items():
        try:
            records, failures = parser(raw)
        except ValueError as exc:
            # 배열 길이 불일치 등 응답 구조 손상. 해당 API만 건너뜀
            print(f"  [ERROR] {name}: 응답 구조 이상 - {exc}")
            continue

        validated[name] = records
        total_failures += len(failures)
        print(f"  [{name:<8}] 통과 {len(records)}건 / 실패 {len(failures)}건")

        # 전량 출력 시 화면이 넘쳐 3건까지만, 메시지도 첫 줄만
        for item, message in failures[:3]:
            first_line = message.splitlines()[0]
            print(f"      - 실패 데이터: {item} -> {first_line}")

    if total_failures:
        print(f"\n  * 총 {total_failures}건이 검증에서 제외되었습니다.")

    if not any(validated.values()):
        print("[FATAL] 검증을 통과한 데이터가 없습니다.", file=sys.stderr)
        return 1

    # 4. 저장 및 성능 비교
    _section("[4] CSV / Parquet 저장 및 성능 비교")
    all_results: list[BenchmarkResult] = []
    for name, records in validated.items():
        if not records:
            continue
        df = records_to_dataframe(records)
        all_results.extend(save_and_benchmark(df, name))

    print_benchmark_table(all_results)

    # 5. 실제 수집량이 72행뿐이라 포맷 오버헤드가 결과를 좌우함.
    #    경향 확인을 위해 동일 데이터를 1000배로 늘려 재측정
    if validated.get("weather"):
        _section("[5] 대용량(72,000행) 조건 재비교")
        large_df = pd.concat([records_to_dataframe(validated["weather"])] * 1000,
                             ignore_index=True)
        print_benchmark_table(save_and_benchmark(large_df, "weather_large"))

    _section("파이프라인 정상 종료")
    return 0


def main() -> None:
    """CLI 진입점."""
    sys.exit(asyncio.run(run()))


if __name__ == "__main__":
    main()
