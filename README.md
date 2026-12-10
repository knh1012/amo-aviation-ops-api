# AMO Aviation Ops API

[항공기상청 항공날씨](https://global.amo.go.kr/index.do)에는 있지만  
[기상청 API허브 항공기상(seqApi=14)](https://apihub.kma.go.kr/apiList.do?seqApi=14)에서는 제공되지 않는  
**운항 지원 기상정보**를 실시간으로 추출해 JSON API로 제공합니다.

> 공식 Open API가 아니라 웹 UI/내부 AJAX·PDF를 재사용하는 **비공식 클라이언트**입니다.  
> 공공 데이터 이용 시 출처(항공기상청)를 명시하고, 과도한 호출을 피하세요.  
> 실제 운항 의사결정에는 반드시 공식 채널을 재확인하세요.

## 왜 필요한가

| 구분 | API허브(seqApi=14) | 항공날씨(global.amo.go.kr) | 본 API |
|------|-------------------|---------------------------|--------|
| METAR/TAF/SIGMET/AIRMET/AMOS 등 | ✅ | ✅ | (참고용으로 일부 포함) |
| 공항기상정보(운항지원 정보문) | ❌ | ✅ PDF | ✅ `/v1/bulletins/airport_weather` |
| 항공교통 기상정보(ATM) | ❌ | ✅ PDF | ✅ `/v1/bulletins/airline_traffic` |
| 항공교통센터 기상정보(ACC) | ❌ | ✅ PDF | ✅ `/v1/bulletins/acc` |
| 우주기상 일일예보 | ❌ | ✅ PDF | ✅ `/v1/bulletins/space_weather` |
| 전국공항 실시간 스냅샷(측풍·활주로·운고) | ❌ (개별 API만) | ✅ 메인맵 | ✅ `/v1/snapshot` |
| 체감온도·측풍 방향이 붙은 공항 요약 | ❌ | ✅ | ✅ `/v1/airports/{icao}` |

## 디렉터리 구조

```text
amo-aviation-ops-api/
├── README.md
├── requirements.txt
├── .gitignore
├── app/
│   ├── main.py       # FastAPI 라우트
│   ├── config.py
│   ├── models.py
│   ├── client.py     # AMO 업스트림 HTTP
│   ├── parsers.py    # HTML/PDF/JSON 정규화
│   └── service.py
├── examples/
│   └── curl.sh
└── tests/
    └── test_parsers.py
```

## 빠른 시작

```bash
cd amo-aviation-ops-api
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8090 --reload
```

OpenAPI 문서: [http://127.0.0.1:8090/docs](http://127.0.0.1:8090/docs)

## API

### `GET /health`

서비스 상태.

### `GET /v1/coverage`

API허브 대비 커버리지 요약.

### `GET /v1/snapshot?icao=RKSI`

국내 공항 실시간 운항기상 스냅샷.  
선택한 공항의 METAR/TAF/체감온도도 포함됩니다.

```bash
curl "http://127.0.0.1:8090/v1/snapshot?icao=RKSI"
```

### `GET /v1/airports/{icao}`

단일 공항 실시간 요약(관측·측풍·METAR·TAF·체감온도).

### `GET /v1/warnings`

공항/급변풍 경보 목록.

| 파라미터 | 설명 |
|----------|------|
| `start` / `end` | `YYYY-MM-DD` |
| `warning_type` | `all`, `강풍`, `저시정`, `급변풍` 등 |
| `station` | `all` 또는 공항명/코드(업스트림 규칙) |

```bash
curl "http://127.0.0.1:8090/v1/warnings?start=2026-12-01&end=2026-12-10&warning_type=all&station=all"
```

### `GET /v1/takeoff/{icao}`

이륙예보 표 데이터(인증키 없이 AMO HTML 추출).

### `GET /v1/bulletins/{kind}`

운항지원 정보문. `kind` 값:

- `airport_weather` — 공항기상정보 (`icao=RKRR|RKSI|...`)
- `airline_traffic` — 항공교통 기상정보
- `acc` — 항공교통센터 기상정보
- `space_weather` — 우주기상 일일예보

```bash
curl "http://127.0.0.1:8090/v1/bulletins/airport_weather?icao=RKRR"
curl "http://127.0.0.1:8090/v1/bulletins/airline_traffic"
curl "http://127.0.0.1:8090/v1/bulletins/acc?include_text=true"
```

응답에 `pdf_url` 과 추출된 `text` 가 포함됩니다.

## 업스트림 메모

| 기능 | 업스트림 |
|------|----------|
| 스냅샷 | `GET /home/weather/map-snapshot.do?air_code=` |
| METAR/TAF/관측/체감 | `POST /home/weather/{metar,taf,observation,apparent-temperature}.do` |
| 경보 | `POST /forecast/airwrng/AirWrngList.do` |
| 정보문 | `/operation/*.do` → `/WEBDATA/INFO/{AIR,ATM,ACC,SWF}/...pdf` |
| 이륙예보 | `GET /forecast/takeoff-forecast.do?stnCd=` |

세션 쿠키가 필요한 경로가 있어, 클라이언트는 먼저 `index.do` 로 워밍업합니다.

## 테스트

```bash
pytest -q
```

## 라이선스 / 고지

- 본 저장소 코드: MIT
- 기상·정보문 데이터 저작권·이용 조건: 항공기상청 / 기상청 정책을 따릅니다.
- 비행 운항에 사용할 경우 반드시 공식 채널로 재확인하세요.
