# 📈 Stock Watch

> 한국 주식 시장 데이터를 매일 가져와 검토 · 분석하는 모듈식 웹 앱.

**현재 상태**: Step 1 완료 — 데이터 모듈 (가격 시계열 적재 + 증분 업데이트).
검색, 즐겨찾기, 차트 분석은 후속 단계에서 추가됩니다.

---

## 🏗 아키텍처

```
stock_app/
├── data_sources/        ← 데이터 소스 추상화 (확장 지점)
│   ├── base.py          ← DataSource 추상 클래스 + 정규화된 스키마
│   ├── pykrx_source.py  ← KRX 비공식 (1순위)
│   ├── fdr_source.py    ← FinanceDataReader (폴백)
│   ├── mock_source.py   ← 결정적 샘플 데이터 (오프라인/테스트)
│   └── factory.py       ← 환경에 맞는 소스를 자동 선택
│
├── core/                ← 비즈니스 로직 / 영속 계층
│   ├── db.py            ← SQLite 스키마 (prices, tickers, favorites, meta)
│   ├── price_repository.py   ← OHLCV 읽기/쓰기 (UPSERT, 멱등)
│   ├── ticker_repository.py  ← 종목 마스터 (검색의 기반)
│   └── sync_service.py  ← 최초 적재 + 증분 업데이트 오케스트레이션
│
├── analysis/            ← 기술적 지표 + 차트 생성
│   ├── indicators.py    ← MA, RSI, MACD, 볼린저밴드 계산
│   └── charting.py      ← Plotly 4단 차트 (캔들+지표+거래량)
│
├── app/                 ← Streamlit UI
│   ├── main.py          ← 데이터 모듈 관리 페이지
│   └── pages/
│       └── 1_📊_Chart.py  ← 차트 분석 페이지
│
├── tests/               ← 단위/통합 테스트 (mock 소스 사용)
├── data/                ← 로컬 SQLite (.gitignore)
├── requirements.txt
└── README.md
```

### 핵심 설계 원칙

1. **소스 추상화** — 모든 소스는 `DataSource` 인터페이스를 구현. 새 소스(KRX OpenAPI 인증키 발급 후 등) 추가 시 다른 코드 수정 0.
2. **정규화된 스키마** — 모든 OHLCV는 `[open, high, low, close, volume]` int64로 통일. 다운스트림이 소스에 의존하지 않음.
3. **멱등 동기화** — `UPSERT` 기반. 같은 날 여러 번 업데이트해도 안전.
4. **증분 업데이트** — 첫 적재 후엔 `last_synced_date`부터 오늘까지만 받음.
5. **장애 격리** — 한 종목이 실패해도 배치 전체가 멈추지 않음 (`SyncReport`).

---

## 🚀 설치 & 실행

### 로컬

```bash
git clone https://github.com/<your-name>/stock-watch.git
cd stock-watch
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/main.py
```

### Streamlit Community Cloud 배포

1. 이 레포를 GitHub에 public으로 푸시
2. https://share.streamlit.io 접속 → "New app"
3. 레포 / 브랜치 / `app/main.py` 선택 → Deploy
4. 코드 push 시 자동 재배포

---

## 🔌 데이터 소스 선택

기본은 자동 폴백 (pykrx → fdr → mock). 강제 지정하려면:

```bash
# 환경 변수
export STOCK_APP_DATA_SOURCE=pykrx

# 또는 코드에서
from data_sources import get_data_source
source = get_data_source("fdr")
```

KRX OpenAPI 인증키가 발급되면 `data_sources/krx_openapi_source.py`를 추가하고 팩토리에 등록만 하면 됩니다 — 다른 모듈은 변경 불필요.

---

## ✅ 테스트

```bash
python -m unittest tests.test_data_pipeline -v
```

mock 데이터를 사용하므로 네트워크 없이 실행됩니다.

---

## 🗺 로드맵

- [x] **Step 1** — 데이터 모듈 (소스 추상화, 저장소, 동기화)
- [x] **Step 2** — 차트 분석 (캔들스틱 + MA/RSI/MACD/볼린저밴드)
- [ ] **Step 3** — 검색 모듈 (코드 / 종목명 유사도 검색)
- [ ] **Step 4** — 즐겨찾기 + 워치리스트 페이지
- [ ] **Step 5** — KRX OpenAPI 소스 추가 (인증키 발급 후)

---

## 📝 라이선스

MIT
