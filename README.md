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

## 4. 실행 결과 (측정 환경: macOS, Python 3.14)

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

## 5. 코드 분석 의견

### 관찰 1 — 소량 데이터에서는 Parquet이 오히려 불리하다
1행짜리 `country`/`ip`는 Parquet 파일이 CSV보다 **30배 이상 크다**(4.26KB vs 0.11KB).
Parquet은 스키마·컬럼 통계·풋터 같은 메타데이터를 파일에 함께 기록하는데,
데이터가 작으면 이 고정 오버헤드가 파일 전체를 차지하기 때문이다.
반대로 72,000행에서는 컬럼 지향 저장 + 딕셔너리 인코딩/압축이 작동해 용량이 162배 작아졌다.
**포맷 선택은 데이터 규모에 따라 달라져야 한다**는 점이 수치로 확인됐다.

### 관찰 2 — 벤치마크는 워밍업 없이는 신뢰할 수 없다
초기 측정에서 Parquet 쓰기가 154ms로 나왔는데, 이는 첫 호출 시
`pyarrow`가 지연 임포트되는 비용이 평균에 섞인 결과였다.
측정 전 1회 워밍업을 추가하자 0.49ms로 크게 낮아졌다.
성능 비교 코드는 반드시 워밍업 + 다회 반복 평균으로 작성해야 한다.

### 관찰 3 — 검증 실패의 처리 단위를 나눠야 한다
스키마 오류를 두 층으로 구분해 처리했다.
- **레코드 단위 오류**(범위 초과 등)는 `ValidationError`를 잡아 실패 목록에 모으고 나머지는 계속 진행
- **응답 구조 오류**(hourly 배열 길이 불일치 등)는 `ValueError`로 즉시 중단

1건이 깨졌다고 72건 전체를 버리면 안 되지만, 응답 구조 자체가 어긋났다면
그대로 저장하는 편이 더 위험하기 때문이다.

### 관찰 4 — `extra="forbid"`가 오탈자를 조기에 잡는다
모델에 정의하지 않은 필드가 들어오면 오류로 처리하도록 설정했다.
API가 필드명을 바꾸거나 코드에 오탈자가 생겼을 때
"조용히 None으로 채워진 컬럼"이 아니라 즉시 예외로 드러난다.

### 개선 사항 (추후 과제)
- **재시도 정책 세분화**: 현재는 모든 `HTTPError`를 재시도한다. 404/400 같은 클라이언트 오류는
  재시도해도 결과가 같으므로 5xx·타임아웃에만 백오프를 적용하는 편이 낫다.
- **동시성 제한**: API가 늘어나면 `asyncio.Semaphore`로 동시 요청 수를 제한해
  상대 서버에 부담을 주지 않도록 해야 한다.
- **부분 실패 허용**: `asyncio.gather(return_exceptions=True)`를 쓰면 1개 API가 죽어도
  나머지 2개는 저장할 수 있다. 현재는 하나라도 실패하면 전체가 중단된다.
- **증분 적재**: 매 실행마다 파일을 덮어쓴다. 날짜별 파티션(`data/weather/date=.../`)으로
  나누면 Parquet의 파티션 프루닝 이점까지 살릴 수 있다.
- **테스트 확장**: 현재 테스트는 모델 검증에 집중돼 있다. `httpx.MockTransport`로
  네트워크를 모킹해 재시도 로직까지 검증하면 커버리지가 올라간다.

## 6. 품질 검사 결과

```
$ ruff check .
All checks passed!

$ pytest -q
..............                                    [100%]
14 passed
```
