from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from app.client import BULLETIN_PAGES, AmoClient
from app.config import settings
from app.models import (
    AirportLive,
    AirportSummaryResponse,
    BulletinKind,
    BulletinResponse,
    CoverageItem,
    CoverageResponse,
    SnapshotResponse,
    TakeoffForecastResponse,
    WarningItem,
    WarningsResponse,
    normalize_icao,
)
from app.parsers import (
    extract_pdf_text,
    parse_airport_row,
    parse_snapshot,
    parse_takeoff_html,
    parse_warnings_html,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def get_snapshot(icao: str = "RKSI") -> SnapshotResponse:
    code = normalize_icao(icao)
    async with AmoClient() as client:
        payload = await client.get_map_snapshot(code)
    airports, selected = parse_snapshot(payload, selected_icao=code)
    return SnapshotResponse(
        source=f"{settings.amo_base_url}/home/weather/map-snapshot.do",
        fetched_at=_now(),
        count=len(airports),
        airports=airports,
        selected=selected,
    )


async def get_airport_summary(icao: str) -> AirportSummaryResponse:
    code = normalize_icao(icao)
    async with AmoClient() as client:
        snapshot = await client.get_map_snapshot(code)
        # snapshot already embeds selected metar/taf/apparent for air_code
        airports, selected = parse_snapshot(snapshot, selected_icao=code)
        if selected is None:
            # fallback: compose from individual endpoints
            metar = await client.post_metar(code)
            taf = await client.post_taf(code)
            apparent = await client.post_apparent_temperature(code)
            obs = await client.post_observation(code)
            row = {
                "stnCd": code,
                "name": code,
                "tm": None,
                "temp": None,
                "wd": None,
                "ws": None,
                "vis": None,
                "base": None,
                "iconText": None,
                "icon": None,
                "rain": None,
                "frsc": None,
                "stnDir": None,
                "cross": None,
                "degree": None,
                "degreeMs": None,
                "wsms": None,
                "baseM": None,
                "tm_utc": None,
            }
            obs_item = ((obs.get("results") or {}).get("items") or [{}])[0]
            if isinstance(obs_item, dict):
                row.update(
                    {
                        "tm": obs_item.get("tm_fc"),
                        "temp": obs_item.get("tp"),
                        "wd": obs_item.get("wd"),
                        "ws": obs_item.get("ws"),
                        "vis": obs_item.get("rvr"),
                        "iconText": obs_item.get("wtext"),
                        "icon": obs_item.get("wicon"),
                        "rain": obs_item.get("rn"),
                    }
                )
            selected = parse_airport_row(
                row,
                extras={"metar": metar, "taf": taf, "apparent": apparent},
            )
            airports = [selected]

    assert selected is not None
    return AirportSummaryResponse(
        source=settings.amo_base_url,
        fetched_at=_now(),
        airport=selected,
    )


async def get_warnings(
    *,
    start: date | None = None,
    end: date | None = None,
    warning_type: str = "all",
    station: str = "all",
) -> WarningsResponse:
    async with AmoClient() as client:
        html = await client.post_warnings_html(
            start=start,
            end=end,
            warning_type=warning_type,
            station=station,
        )
    items: list[WarningItem] = parse_warnings_html(html)
    return WarningsResponse(
        source=f"{settings.amo_base_url}/forecast/alarm.do",
        fetched_at=_now(),
        query={
            "start": (start or date.today()).isoformat() if start or end else None,
            "end": (end or date.today()).isoformat() if start or end else None,
            "warning_type": warning_type,
            "station": station,
        },
        count=len(items),
        items=items,
    )


async def get_takeoff_forecast(icao: str, forecast_day: str | None = None) -> TakeoffForecastResponse:
    code = normalize_icao(icao)
    async with AmoClient() as client:
        html = await client.get_takeoff_html(code, forecast_day=forecast_day)
    items = parse_takeoff_html(html)
    return TakeoffForecastResponse(
        source=f"{settings.amo_base_url}/forecast/takeoff-forecast.do",
        fetched_at=_now(),
        icao=code,
        forecast_day=forecast_day,
        count=len(items),
        items=items,
    )


async def get_bulletin(
    kind: BulletinKind,
    *,
    icao: str | None = None,
    include_text: bool = True,
) -> BulletinResponse:
    meta = BULLETIN_PAGES[kind]
    async with AmoClient() as client:
        html, page_url = await client.get_bulletin_page(kind, icao=icao)
        pdf_path = client.extract_pdf_path(html, kind)
        text: str | None = None
        page_count: int | None = None
        pdf_url: str | None = None
        if pdf_path:
            pdf_url = client.absolute_url(pdf_path)
            if include_text:
                pdf_bytes = await client.download_pdf(pdf_path)
                text, page_count = extract_pdf_text(pdf_bytes, max_pages=settings.pdf_max_pages)

    return BulletinResponse(
        kind=kind,
        title=meta["title"],
        source_page=page_url,
        pdf_url=pdf_url,
        pdf_path=pdf_path,
        icao=normalize_icao(icao) if icao else ("RKRR" if kind == BulletinKind.airport_weather else None),
        fetched_at=_now(),
        text=text,
        page_count=page_count,
    )


def coverage() -> CoverageResponse:
    items = [
        CoverageItem(
            name="전국 공항 실시간 운항기상 스냅샷(측풍·활주로·운고 포함)",
            amo_path="/home/weather/map-snapshot.do",
            in_apihub=False,
            endpoint="GET /v1/snapshot",
        ),
        CoverageItem(
            name="공항기상정보(운항지원 정보문 PDF)",
            amo_path="/operation/operational-weather.do",
            in_apihub=False,
            endpoint="GET /v1/bulletins/airport_weather",
        ),
        CoverageItem(
            name="항공교통 기상정보(ATM PDF)",
            amo_path="/operation/airline-traffic.do",
            in_apihub=False,
            endpoint="GET /v1/bulletins/airline_traffic",
        ),
        CoverageItem(
            name="항공교통센터 기상정보(ACC PDF)",
            amo_path="/operation/acc.do",
            in_apihub=False,
            endpoint="GET /v1/bulletins/acc",
        ),
        CoverageItem(
            name="우주기상 일일예보(SWF PDF)",
            amo_path="/operation/space-weather.do",
            in_apihub=False,
            endpoint="GET /v1/bulletins/space_weather",
        ),
        CoverageItem(
            name="공항/급변풍 경보 목록",
            amo_path="/forecast/alarm.do",
            in_apihub=True,  # API허브 getWarning 과 유사하나 AMO UI 목록·급변풍 표출을 래핑
            endpoint="GET /v1/warnings",
        ),
        CoverageItem(
            name="이륙예보(표 형태)",
            amo_path="/forecast/takeoff-forecast.do",
            in_apihub=True,  # API허브 AirInfoService 와 유사, 인증키 없이 AMO HTML 추출
            endpoint="GET /v1/takeoff/{icao}",
        ),
        CoverageItem(
            name="공항 실시간 요약(체감온도·측풍 포함)",
            amo_path="/home/weather/*",
            in_apihub=False,
            endpoint="GET /v1/airports/{icao}",
        ),
    ]
    return CoverageResponse(
        description=(
            "기상청 API허브 항공기상(https://apihub.kma.go.kr/apiList.do?seqApi=14)에 없거나 "
            "웹(항공날씨)에서만 바로 쓸 수 있는 운항 관련 기상정보를 "
            "https://global.amo.go.kr 에서 실시간 추출한다."
        ),
        items=items,
    )


def airport_catalog() -> list[dict[str, Any]]:
    return [
        {"icao": "RKSI", "name": "인천"},
        {"icao": "RKSS", "name": "김포"},
        {"icao": "RKPC", "name": "제주"},
        {"icao": "RKPK", "name": "김해"},
        {"icao": "RKTU", "name": "청주"},
        {"icao": "RKTN", "name": "대구"},
        {"icao": "RKJJ", "name": "광주"},
        {"icao": "RKJB", "name": "무안"},
        {"icao": "RKPU", "name": "울산"},
        {"icao": "RKJY", "name": "여수"},
        {"icao": "RKNY", "name": "양양"},
        {"icao": "RKTH", "name": "포항경주"},
        {"icao": "RKPS", "name": "사천"},
        {"icao": "RKNW", "name": "원주"},
        {"icao": "RKJK", "name": "군산"},
    ]
