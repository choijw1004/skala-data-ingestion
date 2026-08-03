"""CSV / Parquet 저장 및 읽기·쓰기 성능 비교 모듈.

동일한 DataFrame을 두 형식으로 저장한 뒤
쓰기 시간 / 읽기 시간 / 파일 크기를 측정해 비교표로 출력한다.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from src.config import DATA_DIR

# 측정 노이즈를 줄이기 위해 동일 작업을 반복 실행하고 평균을 낸다.
REPEAT = 5


@dataclass
class BenchmarkResult:
    """단일 (데이터셋, 형식) 조합에 대한 성능 측정 결과."""

    dataset: str
    fmt: str
    rows: int
    write_sec: float
    read_sec: float
    size_kb: float


def records_to_dataframe(records: list[BaseModel]) -> pd.DataFrame:
    """Pydantic 모델 리스트를 DataFrame으로 변환한다.

    model_dump()로 파이썬 기본 타입 딕셔너리를 얻은 뒤 DataFrame을 구성한다.
    """
    return pd.DataFrame([r.model_dump() for r in records])


def _measure(func, repeat: int = REPEAT) -> float:
    """func를 repeat회 실행하고 평균 소요 시간(초)을 반환한다.

    첫 호출에는 라이브러리 지연 임포트(pyarrow 등) 비용이 섞이므로
    측정 전에 워밍업으로 1회 실행해 순수 I/O 시간만 비교되도록 한다.
    """
    func()  # 워밍업 (측정에서 제외)

    total = 0.0
    for _ in range(repeat):
        started = time.perf_counter()
        func()
        total += time.perf_counter() - started
    return total / repeat


def save_and_benchmark(df: pd.DataFrame, dataset: str) -> list[BenchmarkResult]:
    """DataFrame을 CSV와 Parquet으로 저장하면서 읽기/쓰기 시간을 측정한다.

    Args:
        df: 저장할 데이터
        dataset: 파일 이름에 사용할 데이터셋 이름 (예: "weather")

    Returns:
        CSV / Parquet 각각의 측정 결과 리스트
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    csv_path: Path = DATA_DIR / f"{dataset}.csv"
    parquet_path: Path = DATA_DIR / f"{dataset}.parquet"

    results: list[BenchmarkResult] = []

    # --- CSV ---
    # index=False: pandas 기본 인덱스가 불필요한 컬럼으로 저장되는 것을 방지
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

    # --- Parquet ---
    # 컬럼 지향 + 압축 포맷이라 일반적으로 용량이 작고 읽기가 빠르다.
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
    """측정 결과를 정렬된 표 형태로 콘솔에 출력한다."""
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

    # 데이터셋별로 CSV 대비 Parquet의 상대 성능을 요약한다.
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
