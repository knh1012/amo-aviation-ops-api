from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.config import settings
from app.models import (
    AirportSummaryResponse,
    BulletinKind,
    BulletinResponse,
    CoverageResponse,
    HealthResponse,
    SnapshotResponse,
    TakeoffForecastResponse,
    WarningsResponse,
)
from app.service import (
    airport_catalog,
    coverage,
    get_airport_summary,
    get_bulletin,
    get_snapshot,
    get_takeoff_forecast,
    get_warnings,
)

app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description=(
        "항공기상청 항공날씨(https://global.amo.go.kr)에서 "
        "기상청 API허브 항공기상(seqApi=14)에 없는 운항 관련 기상정보를 "
        "실시간 추출해 JSON 으로 제공하는 비공식 API입니다."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=__version__,
        upstream=settings.amo_base_url,
    )


@app.get("/v1/coverage", response_model=CoverageResponse, tags=["system"])
async def get_coverage() -> CoverageResponse:
    """API허브 대비 본 서비스 커버리지 요약."""
    return coverage()


@app.get("/v1/airports", tags=["airports"])
async def list_airports() -> dict[str, Any]:
    return {"count": len(airport_catalog()), "items": airport_catalog()}


@app.get("/v1/snapshot", response_model=SnapshotResponse, tags=["live"])
async def snapshot(
    icao: Annotated[str, Query(min_length=3, max_length=8, examples=["RKSI"])] = "RKSI",
) -> SnapshotResponse:
    """
    국내 공항 실시간 운항기상 스냅샷.

    측풍·활주로 방향·운고·시정 등 메인 맵 카드 정보를 포함합니다.
    `icao` 로 선택한 공항의 METAR/TAF/체감온도도 함께 붙습니다.
    """
    try:
        return await get_snapshot(icao)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"upstream error: {exc}") from exc


@app.get("/v1/airports/{icao}", response_model=AirportSummaryResponse, tags=["live"])
async def airport_summary(icao: str) -> AirportSummaryResponse:
    """단일 공항 실시간 요약(관측·METAR·TAF·체감온도·측풍)."""
    try:
        return await get_airport_summary(icao)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"upstream error: {exc}") from exc


@app.get("/v1/warnings", response_model=WarningsResponse, tags=["warnings"])
async def warnings(
    start: date | None = Query(default=None, description="조회 시작일 YYYY-MM-DD"),
    end: date | None = Query(default=None, description="조회 종료일 YYYY-MM-DD"),
    warning_type: str = Query(default="all", description="경보종류(all/강풍/저시정/호우/대설/뇌우/태풍/구름고도/황사/기타/급변풍)"),
    station: str = Query(default="all", description="공항코드 또는 all"),
) -> WarningsResponse:
    """공항/급변풍 경보 목록."""
    try:
        return await get_warnings(
            start=start,
            end=end,
            warning_type=warning_type,
            station=station,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"upstream error: {exc}") from exc


@app.get("/v1/takeoff/{icao}", response_model=TakeoffForecastResponse, tags=["forecast"])
async def takeoff(
    icao: str,
    forecast_day: str | None = Query(default=None, description="이륙예보 기준일 YYYYMMDD (옵션)"),
) -> TakeoffForecastResponse:
    """이륙예보 표 데이터."""
    try:
        return await get_takeoff_forecast(icao, forecast_day=forecast_day)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"upstream error: {exc}") from exc


@app.get("/v1/bulletins/{kind}", response_model=BulletinResponse, tags=["bulletins"])
async def bulletins(
    kind: BulletinKind,
    icao: str | None = Query(
        default=None,
        description="공항기상정보(airport_weather)만 사용. RKRR=전국, RKSI 등",
    ),
    include_text: bool = Query(default=True, description="PDF 본문 텍스트 추출 여부"),
) -> BulletinResponse:
    """
    운항지원 정보문(공항기상정보 / 항공교통기상정보 / ACC / 우주기상).

    API허브 seqApi=14 에는 없는 PDF 정보문을 최신본 기준으로 반환합니다.
    """
    try:
        return await get_bulletin(kind, icao=icao, include_text=include_text)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"upstream error: {exc}") from exc
