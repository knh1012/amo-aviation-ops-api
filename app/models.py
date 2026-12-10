from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class BulletinKind(str, Enum):
    """기상청 API허브(seqApi=14)에 없는 운항지원 정보문 종류."""

    airport_weather = "airport_weather"  # 공항기상정보 (AIR)
    airline_traffic = "airline_traffic"  # 항공교통 기상정보 (ATM)
    acc = "acc"  # 항공교통센터 기상정보 (ACC)
    space_weather = "space_weather"  # 우주기상 일일예보 (SWF)


class WarningType(str, Enum):
    all = "all"
    strong_wind = "강풍"
    low_vis = "저시정"
    heavy_rain = "호우"
    heavy_snow = "대설"
    thunderstorm = "뇌우"
    typhoon = "태풍"
    cloud_base = "구름고도"
    yellow_dust = "황사"
    other = "기타"
    wind_shear = "급변풍"


class AirportLive(BaseModel):
    icao: str
    name: str | None = None
    observed_at: str | None = None
    observed_at_utc: str | None = None
    temperature_c: str | None = None
    apparent_temperature_c: str | None = None
    wind_direction: str | None = None
    wind_speed_kt: str | None = None
    wind_speed_ms: str | None = None
    visibility: str | None = None
    ceiling_ft: str | None = None
    ceiling_m: str | None = None
    weather_text: str | None = None
    weather_icon: str | None = None
    rain: str | None = None
    snow_cover: str | None = None
    runway: str | None = None
    crosswind: str | None = None
    crosswind_kt: str | None = None
    crosswind_ms: str | None = None
    metar: str | None = None
    taf: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class SnapshotResponse(BaseModel):
    source: str
    fetched_at: datetime
    count: int
    airports: list[AirportLive]
    selected: AirportLive | None = None


class AirportSummaryResponse(BaseModel):
    source: str
    fetched_at: datetime
    airport: AirportLive


class WarningItem(BaseModel):
    airport_name: str | None = None
    issued_at_utc: str | None = None
    warning_type: str | None = None
    message_status: str | None = None
    extension_or_cancel: str | None = None
    start_utc: str | None = None
    end_utc: str | None = None
    content: str | None = None


class WarningsResponse(BaseModel):
    source: str
    fetched_at: datetime
    query: dict[str, Any]
    count: int
    items: list[WarningItem]


class TakeoffForecastItem(BaseModel):
    forecast_time_utc: str | None = None
    wind_direction_deg: str | None = None
    wind_speed_kt: str | None = None
    temperature_c: str | None = None
    qnh_inhg: str | None = None
    qnh_hpa: str | None = None


class TakeoffForecastResponse(BaseModel):
    source: str
    fetched_at: datetime
    icao: str
    forecast_day: str | None = None
    count: int
    items: list[TakeoffForecastItem]


class BulletinResponse(BaseModel):
    kind: BulletinKind
    title: str
    source_page: str
    pdf_url: str | None = None
    pdf_path: str | None = None
    icao: str | None = None
    fetched_at: datetime
    text: str | None = None
    page_count: int | None = None
    note: str = (
        "항공기상청 항공날씨(global.amo.go.kr) 운항지원 정보문. "
        "기상청 API허브 항공기상(seqApi=14)에는 동일 정보문이 제공되지 않습니다."
    )


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    upstream: str


class CoverageItem(BaseModel):
    name: str
    amo_path: str
    in_apihub: bool
    endpoint: str


class CoverageResponse(BaseModel):
    description: str
    items: list[CoverageItem]


def normalize_icao(value: str) -> str:
    return value.strip().upper()


class AirportQuery(BaseModel):
    icao: str = Field(..., min_length=3, max_length=8, examples=["RKSI"])

    @field_validator("icao")
    @classmethod
    def upper_icao(cls, value: str) -> str:
        return normalize_icao(value)
