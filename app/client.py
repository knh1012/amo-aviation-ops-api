from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any
from urllib.parse import urljoin

import httpx

from app.config import settings
from app.models import BulletinKind

BULLETIN_PAGES: dict[BulletinKind, dict[str, str]] = {
    BulletinKind.airport_weather: {
        "title": "공항기상정보",
        "path": "/operation/operational-weather.do",
        "pdf_prefix": "/WEBDATA/INFO/AIR/",
    },
    BulletinKind.airline_traffic: {
        "title": "항공교통 기상정보",
        "path": "/operation/airline-traffic.do",
        "pdf_prefix": "/WEBDATA/INFO/ATM/",
    },
    BulletinKind.acc: {
        "title": "항공교통센터 기상정보",
        "path": "/operation/acc.do",
        "pdf_prefix": "/WEBDATA/INFO/ACC/",
    },
    BulletinKind.space_weather: {
        "title": "우주기상 일일예보",
        "path": "/operation/space-weather.do",
        "pdf_prefix": "/WEBDATA/INFO/SWF/",
    },
}

PDF_RE = re.compile(r"""(/WEBDATA/INFO/(?:AIR|ATM|ACC|SWF)/[^"'\\\s>]+\.pdf)""", re.I)


class AmoClient:
    """
    항공기상청 항공날씨(global.amo.go.kr) UI가 호출하는 엔드포인트를 재사용한다.

    세션 쿠키가 필요한 경로가 있어, 첫 요청 전 index.do 로 워밍업한다.
    """

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = (base_url or settings.amo_base_url).rstrip("/")
        self.timeout = timeout if timeout is not None else settings.amo_timeout_seconds
        self._client = client
        self._owns_client = client is None
        self._warmed = False

    async def __aenter__(self) -> AmoClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                headers={
                    "User-Agent": settings.amo_user_agent,
                    "Referer": settings.amo_referer,
                    "Accept": "application/json, text/javascript, text/html, */*; q=0.01",
                    "X-Requested-With": "XMLHttpRequest",
                },
                follow_redirects=True,
            )
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None
            self._warmed = False

    def _require(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("Client is not started. Use `async with AmoClient()`.")
        return self._client

    async def warm(self) -> None:
        if self._warmed:
            return
        client = self._require()
        await client.get("/index.do", headers={"Accept": "text/html"})
        self._warmed = True

    async def get_map_snapshot(self, icao: str = "RKSI") -> dict[str, Any]:
        await self.warm()
        client = self._require()
        response = await client.get(
            "/home/weather/map-snapshot.do",
            params={"air_code": icao.upper()},
            headers={"Accept": "application/json"},
        )
        response.raise_for_status()
        return response.json()

    async def post_metar(self, icao: str) -> dict[str, Any]:
        await self.warm()
        client = self._require()
        response = await client.post(
            "/home/weather/metar.do",
            data={"air_code": icao.upper()},
            headers={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"},
        )
        response.raise_for_status()
        return response.json()

    async def post_taf(self, icao: str) -> dict[str, Any]:
        await self.warm()
        client = self._require()
        response = await client.post(
            "/home/weather/taf.do",
            data={"air_code": icao.upper()},
            headers={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"},
        )
        response.raise_for_status()
        return response.json()

    async def post_observation(self, icao: str) -> dict[str, Any]:
        await self.warm()
        client = self._require()
        response = await client.post(
            "/home/weather/observation.do",
            data={"air_code": icao.upper()},
            headers={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"},
        )
        response.raise_for_status()
        return response.json()

    async def post_apparent_temperature(self, icao: str) -> dict[str, Any]:
        await self.warm()
        client = self._require()
        response = await client.post(
            "/home/weather/apparent-temperature.do",
            data={"air_code": icao.upper()},
            headers={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"},
        )
        response.raise_for_status()
        return response.json()

    async def post_warnings_html(
        self,
        *,
        start: date | None = None,
        end: date | None = None,
        warning_type: str = "all",
        station: str = "all",
    ) -> str:
        await self.warm()
        client = self._require()
        end = end or date.today()
        start = start or (end - timedelta(days=7))
        payload = {
            "tmSt": start.strftime("%Y.%m.%d"),
            "tmEd": end.strftime("%Y.%m.%d"),
            "wrngType": warning_type,
            "stnCd": station,
        }
        path = (
            "/airwrng/AirWrngPkList.do"
            if station and station.lower() != "all"
            else "/forecast/airwrng/AirWrngList.do"
        )
        response = await client.post(
            path,
            data=payload,
            headers={
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "Accept": "text/html, */*; q=0.01",
                "Referer": f"{self.base_url}/forecast/alarm.do",
            },
        )
        response.raise_for_status()
        return response.text

    async def get_takeoff_html(self, icao: str, forecast_day: str | None = None) -> str:
        await self.warm()
        client = self._require()
        params: dict[str, str] = {"stnCd": icao.upper()}
        if forecast_day:
            params["fcstDay"] = forecast_day
        response = await client.get(
            "/forecast/takeoff-forecast.do",
            params=params,
            headers={"Accept": "text/html", "Referer": f"{self.base_url}/forecast/takeoff-forecast.do"},
        )
        response.raise_for_status()
        return response.text

    async def get_bulletin_page(
        self,
        kind: BulletinKind,
        *,
        icao: str | None = None,
    ) -> tuple[str, str]:
        """Return (html, absolute_page_url)."""
        await self.warm()
        client = self._require()
        meta = BULLETIN_PAGES[kind]
        path = meta["path"]
        if kind == BulletinKind.airport_weather:
            response = await client.post(
                path,
                data={"stnNm": (icao or "RKRR").upper()},
                headers={
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "Accept": "text/html",
                    "Referer": urljoin(self.base_url + "/", path.lstrip("/")),
                },
            )
        else:
            response = await client.get(
                path,
                headers={
                    "Accept": "text/html",
                    "Referer": urljoin(self.base_url + "/", path.lstrip("/")),
                },
            )
        response.raise_for_status()
        return response.text, urljoin(self.base_url + "/", path.lstrip("/"))

    def extract_pdf_path(self, html: str, kind: BulletinKind) -> str | None:
        prefix = BULLETIN_PAGES[kind]["pdf_prefix"]
        matches = PDF_RE.findall(html)
        for path in matches:
            if path.startswith(prefix):
                return path
        return matches[0] if matches else None

    async def download_pdf(self, pdf_path: str) -> bytes:
        await self.warm()
        client = self._require()
        path = pdf_path if pdf_path.startswith("/") else f"/{pdf_path}"
        response = await client.get(
            path,
            headers={"Accept": "application/pdf,*/*", "Referer": settings.amo_referer},
        )
        response.raise_for_status()
        return response.content

    def absolute_url(self, path: str) -> str:
        return urljoin(self.base_url + "/", path.lstrip("/"))
