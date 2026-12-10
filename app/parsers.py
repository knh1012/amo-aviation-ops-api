from __future__ import annotations

import io
import re
from typing import Any

from bs4 import BeautifulSoup
from pypdf import PdfReader

from app.models import AirportLive, TakeoffForecastItem, WarningItem


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"null", "none", "-"}:
        return None
    return text


def _first_item(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    if not payload:
        return None
    results = payload.get("results") or {}
    items = results.get("items")
    if isinstance(items, list) and items:
        return items[0] if isinstance(items[0], dict) else None
    if isinstance(items, dict):
        return items
    return None


def parse_airport_row(row: dict[str, Any], *, extras: dict[str, Any] | None = None) -> AirportLive:
    extras = extras or {}
    metar_payload = extras.get("metar") or {}
    taf_payload = extras.get("taf") or {}
    apparent_payload = extras.get("apparent") or {}

    metar_item = _first_item(metar_payload) or {}
    taf_item = _first_item(taf_payload) or {}
    apparent_item = _first_item(apparent_payload) or apparent_payload.get("results", {}).get("items") or {}
    if not isinstance(apparent_item, dict):
        apparent_item = {}

    return AirportLive(
        icao=_clean(row.get("stnCd")) or "",
        name=_clean(row.get("name")),
        observed_at=_clean(row.get("tm")),
        observed_at_utc=_clean(row.get("tm_utc")),
        temperature_c=_clean(row.get("temp")),
        apparent_temperature_c=_clean(apparent_item.get("pertemp")),
        wind_direction=_clean(row.get("wd")),
        wind_speed_kt=_clean(row.get("ws")),
        wind_speed_ms=_clean(row.get("wsms")),
        visibility=_clean(row.get("vis") or row.get("vis2020")),
        ceiling_ft=_clean(row.get("base")),
        ceiling_m=_clean(row.get("baseM")),
        weather_text=_clean(row.get("iconText")),
        weather_icon=_clean(row.get("icon")),
        rain=_clean(row.get("rain")),
        snow_cover=_clean(row.get("frsc")),
        runway=_clean(row.get("stnDir")),
        crosswind=_clean(row.get("cross")),
        crosswind_kt=_clean(row.get("degree")),
        crosswind_ms=_clean(row.get("degreeMs")),
        metar=_clean(metar_item.get("metar")),
        taf=_clean(taf_item.get("taf")),
        raw=row,
    )


def parse_snapshot(payload: dict[str, Any], selected_icao: str | None = None) -> tuple[list[AirportLive], AirportLive | None]:
    weather_rows = payload.get("weather") or []
    airports = [parse_airport_row(row) for row in weather_rows if isinstance(row, dict) and row.get("stnCd")]

    selected: AirportLive | None = None
    if selected_icao:
        code = selected_icao.upper()
        selected_row = next((r for r in weather_rows if str(r.get("stnCd", "")).upper() == code), None)
        if selected_row is not None:
            selected = parse_airport_row(
                selected_row,
                extras={
                    "metar": payload.get("metar"),
                    "taf": payload.get("taf"),
                    "apparent": payload.get("apparent"),
                },
            )
            # keep list entry enriched as well
            airports = [
                selected if a.icao == selected.icao else a
                for a in airports
            ]
    return airports, selected


def parse_warnings_html(html: str) -> list[WarningItem]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table")
    if table is None:
        return []

    items: list[WarningItem] = []
    for tr in table.find_all("tr"):
        cells = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.find_all("td")]
        if len(cells) < 7:
            continue
        if "해당 데이터가 없습니다" in "".join(cells):
            continue
        items.append(
            WarningItem(
                airport_name=_clean(cells[0]),
                issued_at_utc=_clean(cells[1]),
                warning_type=_clean(cells[2]),
                message_status=_clean(cells[3]),
                extension_or_cancel=_clean(cells[4]),
                start_utc=_clean(cells[5]),
                end_utc=_clean(cells[6]),
                content=_clean(cells[7]) if len(cells) > 7 else None,
            )
        )
    return items


def parse_takeoff_html(html: str) -> list[TakeoffForecastItem]:
    soup = BeautifulSoup(html, "lxml")
    items: list[TakeoffForecastItem] = []
    for table in soup.find_all("table"):
        headers = [th.get_text(" ", strip=True) for th in table.find_all("th")]
        joined = " ".join(headers)
        # 이륙예보 표: 예보시각 / 풍향 / 풍속 / 기온 / QNH
        if "풍속" not in joined and "kt" not in joined.lower():
            continue
        for tr in table.find_all("tr"):
            cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(cells) < 6:
                continue
            if not re.match(r"\d{4}-\d{2}-\d{2}", cells[0]):
                continue
            items.append(
                TakeoffForecastItem(
                    forecast_time_utc=_clean(cells[0]),
                    wind_direction_deg=_clean(cells[1]),
                    wind_speed_kt=_clean(cells[2]),
                    temperature_c=_clean(cells[3]),
                    qnh_inhg=_clean(cells[4]),
                    qnh_hpa=_clean(cells[5]),
                )
            )
        if items:
            break
    return items


def extract_pdf_text(data: bytes, max_pages: int = 8) -> tuple[str, int]:
    reader = PdfReader(io.BytesIO(data))
    total = len(reader.pages)
    chunks: list[str] = []
    for idx, page in enumerate(reader.pages[:max_pages]):
        text = page.extract_text() or ""
        text = text.strip()
        if text:
            chunks.append(text)
    return "\n\n".join(chunks).strip(), total
