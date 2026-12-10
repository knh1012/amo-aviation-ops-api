from app.parsers import parse_snapshot, parse_takeoff_html, parse_warnings_html


def test_parse_snapshot_selected():
    payload = {
        "weather": [
            {
                "stnCd": "RKSI",
                "name": "인천",
                "tm": "2026년 12월 10일(목) 18:00 KST",
                "tm_utc": "12월 10일(목) 09:00 UTC",
                "temp": "5.5 ℃",
                "wd": "50°",
                "ws": "7",
                "wsms": "3",
                "vis": "10km ↑",
                "base": "700",
                "baseM": "213.36",
                "iconText": "구름많음",
                "icon": "23",
                "rain": "-",
                "frsc": "-",
                "stnDir": "15L",
                "cross": "좌측풍",
                "degree": "7",
                "degreeMs": "3",
            }
        ],
        "metar": {
            "results": {
                "items": [{"air_code": "RKSI", "metar": "METAR RKSI ...="}],
                "status": {"code": "200"},
            }
        },
        "taf": {
            "results": {
                "items": [{"air_code": "RKSI", "taf": "TAF RKSI ...="}],
                "status": {"code": "200"},
            }
        },
        "apparent": {"results": {"items": {"pertemp": "2.7"}, "status": {"code": "200"}}},
    }
    airports, selected = parse_snapshot(payload, selected_icao="RKSI")
    assert len(airports) == 1
    assert selected is not None
    assert selected.icao == "RKSI"
    assert selected.crosswind == "좌측풍"
    assert selected.apparent_temperature_c == "2.7"
    assert selected.metar and selected.metar.startswith("METAR")


def test_parse_warnings_html():
    html = """
    <table>
      <tr><th>공항명</th><th>발표</th><th>경보</th><th>상태</th><th>연장/해제</th><th>시작</th><th>끝</th><th>내용</th></tr>
      <tr>
        <td>인천</td><td>2026-12-08 08:30</td><td>강풍</td><td>-</td><td>-</td>
        <td>2026-12-08 08:30</td><td>2026-12-08 12:00</td>
        <td>RKSI AD WRNG 1 VALID 080830/081200=</td>
      </tr>
    </table>
    """
    items = parse_warnings_html(html)
    assert len(items) == 1
    assert items[0].airport_name == "인천"
    assert items[0].warning_type == "강풍"
    assert "AD WRNG" in (items[0].content or "")


def test_parse_takeoff_html():
    html = """
    <table>
      <thead>
        <tr>
          <th>예보시각UTC</th><th>풍향(°)</th><th>풍속(kt)</th><th>기온(℃)</th>
          <th colspan="2">기압QNH</th>
        </tr>
      </thead>
      <tbody>
        <tr class="text-center">
          <td>2026-12-10 10:00</td><td>80</td><td>2</td><td>7</td><td>3012</td><td>1019.9</td>
        </tr>
      </tbody>
    </table>
    """
    items = parse_takeoff_html(html)
    assert len(items) == 1
    assert items[0].forecast_time_utc == "2026-12-10 10:00"
    assert items[0].qnh_hpa == "1019.9"
