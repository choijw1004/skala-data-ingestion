# SKALA Day 1 종합 실습 — 비동기 데이터 수집 파이프라인

3개 공개 API를 `asyncio.gather()`로 동시에 수집하고, Pydantic v2로 스키마를 검증한 뒤
CSV / Parquet 두 형식으로 저장하며 읽기·쓰기 성능을 비교하는 파이프라인.

## 1. 수집 대상 API

| 별칭 | 출처 | 내용 |
|---|---|---|
| `weather` | Open-Meteo | 서울 3일치 시간대별 기온·강수확률 (72행) |
| `country` | Countries.dev | 한국(KOR) 국가 기본 정보 (1행) |
| `ip` | ip-api | IP(8.8.8.8) 기반 지역 정보 (1행) |

## 2. 폴더 구조

```
SKALA_Data_Ingestion/
├── src/
│   ├── config.py     # 엔드포인트·경로·타임아웃 등 전역 설정
│   ├── fetch.py      # asyncio + httpx 비동기 수집 (동시/순차 비교 포함)
│   ├── models.py     # Pydantic v2 모델 (타입·범위·커스텀 validator)
│   ├── validate.py   # 원본 JSON -> 필드 추출 -> 레코드 단위 검증
│   ├── storage.py    # CSV/Parquet 저장 + 성능 측정
│   └── main.py       # 파이프라인 진입점
├── tests/test_models.py
├── data/             # 실행 결과물 (CSV / Parquet)
├── requirements.txt
└── pyproject.toml    # ruff / pytest 설정
```

## 3. 실행 방법

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m src.main                 # 파이프라인 실행
pytest -q                          # 테스트
ruff check .                       # 스타일 검사
```

## 4. 실행 결과 (측정 환경: macOS(Apple Silicon M3 Pro, Python 3.14)

### 4-1. 비동기 수집

```
동시 수집 1.203s vs 순차 수집 1.714s  →  약 1.42배 단축
```

가장 느린 요청(Open-Meteo, 약 1.1초)이 전체 소요 시간을 결정한다.
즉 동시 수집의 총 시간은 `sum(요청시간)`이 아니라 `max(요청시간)`에 수렴한다.

### 4-2. 스키마 검증

```
[weather ] 통과 72건 / 실패 0건
[country ] 통과  1건 / 실패 0건
[ip      ] 통과  1건 / 실패 0건
```

### 4-3. CSV vs Parquet

실제 수집 데이터(72행):

| dataset | format | rows | write(ms) | read(ms) | size(KB) |
|---|---|---:|---:|---:|---:|
| weather | CSV | 72 | 0.615 | 0.519 | 1.96 |
| weather | Parquet | 72 | 0.492 | 0.590 | 3.45 |
| country | CSV | 1 | 0.213 | 0.258 | 0.11 |
| country | Parquet | 1 | 0.576 | 0.666 | 4.26 |
| ip | CSV | 1 | 0.273 | 0.289 | 0.14 |
| ip | Parquet | 1 | 0.533 | 0.713 | 5.17 |

동일 데이터를 1,000배로 늘린 대용량 조건(72,000행):

| dataset | format | rows | write(ms) | read(ms) | size(KB) |
|---|---|---:|---:|---:|---:|
| weather_large | CSV | 72,000 | 51.507 | 11.164 | 1915.08 |
| weather_large | Parquet | 72,000 | 3.277 | 0.916 | **11.77** |

→ 쓰기 **15.7배**, 읽기 **12.2배**, 용량 **162.8배** Parquet 우위.

## 5. 품질 검사 결과

```
$ ruff check .
All checks passed!

$ pytest -q
..............                                    [100%]
14 passed
```
