"""검증 통과 데이터의 CSV / Parquet 저장 및 성능 비교."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from src.config import DATA_DIR

# 단발 측정은 편차가 커서 다회 평균 사용
REPEAT = 5


@dataclass
class BenchmarkResult:
    """(데이터셋, 포맷) 한 조합의 측정값."""

    dataset: str
    fmt: str
    rows: int
    write_sec: float
    read_sec: float
    size_kb: float


def records_to_dataframe(records: list[BaseModel]) -> pd.DataFrame:
    """Pydantic 모델 목록을 DataFrame으로 변환."""
    return pd.DataFrame([r.model_dump() for r in records])


def _measure(func, repeat: int = REPEAT) -> float:
    """func를 repeat회 실행한 평균 소요 시간(초)."""
    # 워밍업. 초기엔 이 호출이 없어 Parquet 쓰기가 154ms로 측정됐는데,
    # 첫 호출에 딸려오는 pyarrow import 비용이 평균에 섞인 탓이었음
    func()

    total = 0.0
    for _ in range(repeat):
        started = time.perf_counter()
        func()
        total += time.perf_counter() - started
    return total / repeat


def save_and_benchmark(df: pd.DataFrame, dataset: str) -> list[BenchmarkResult]:
    """두 포맷으로 저장하며 읽기/쓰기 시간과 파일 크기 측정.

    Args:
        df: 저장할 데이터
        dataset: 파일명에 사용할 이름 (예: "weather")

    Returns:
        CSV, Parquet 순서의 측정 결과
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    csv_path: Path = DATA_DIR / f"{dataset}.csv"
    parquet_path: Path = DATA_DIR / f"{dataset}.parquet"

    results: list[BenchmarkResult] = []

    # index=False 누락 시 이름 없는 인덱스 컬럼이 함께 저장됨
    csv_write = _measure(lambda: df.to_csv(csv_path, index=False))
    csv_read = _measure(lambda: pd.read_csv(csv_path))
    results.append(
        BenchmarkResult(
            dataset=dataset,
            fmt="CSV",
            rows=len(df),
            write_sec=csv_write,
            read_sec=csv_read,
            size_kb=csv_path.stat().st_size / 1024,
        )
    )

    pq_write = _measure(lambda: df.to_parquet(parquet_path, engine="pyarrow", index=False))
    pq_read = _measure(lambda: pd.read_parquet(parquet_path, engine="pyarrow"))
    results.append(
        BenchmarkResult(
            dataset=dataset,
            fmt="Parquet",
            rows=len(df),
            write_sec=pq_write,
            read_sec=pq_read,
            size_kb=parquet_path.stat().st_size / 1024,
        )
    )

    return results


def print_benchmark_table(results: list[BenchmarkResult]) -> None:
    """측정 결과를 표 형태로 출력."""
    header = (
        f"{'dataset':<16}{'format':<10}{'rows':>6}"
        f"{'write(ms)':>12}{'read(ms)':>12}{'size(KB)':>12}"
    )
    print(header)
    print("-" * len(header))
    for r in results:
        print(
            f"{r.dataset:<16}{r.fmt:<10}{r.rows:>6}"
            f"{r.write_sec * 1000:>12.3f}{r.read_sec * 1000:>12.3f}{r.size_kb:>12.2f}"
        )

    # 절대 시간만으로는 체감이 어려워 배수도 함께 산출
    print("\n[요약] CSV 대비 Parquet 배수 (1보다 크면 Parquet이 유리)")
    by_dataset: dict[str, dict[str, BenchmarkResult]] = {}
    for r in results:
        by_dataset.setdefault(r.dataset, {})[r.fmt] = r

    for dataset, pair in by_dataset.items():
        csv_r, pq_r = pair.get("CSV"), pair.get("Parquet")
        if not csv_r or not pq_r:
            continue
        print(
            f"  - {dataset:<16} "
            f"쓰기 {csv_r.write_sec / pq_r.write_sec:>5.2f}x | "
            f"읽기 {csv_r.read_sec / pq_r.read_sec:>5.2f}x | "
            f"용량 {csv_r.size_kb / pq_r.size_kb:>5.2f}x"
        )
