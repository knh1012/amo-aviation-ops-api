import asyncio

from app.models import BulletinKind
from app.service import get_bulletin, get_snapshot, get_takeoff_forecast, get_warnings


async def main() -> None:
    snap = await get_snapshot("RKSI")
    print("snapshot", snap.count, snap.selected.icao if snap.selected else None, snap.selected.weather_text if snap.selected else None)

    warn = await get_warnings()
    print("warnings", warn.count)

    takeoff = await get_takeoff_forecast("RKSI")
    print("takeoff", takeoff.count)

    for kind in BulletinKind:
        bulletin = await get_bulletin(kind, icao="RKRR" if kind == BulletinKind.airport_weather else None, include_text=False)
        print(kind.value, bulletin.pdf_url)


if __name__ == "__main__":
    asyncio.run(main())
