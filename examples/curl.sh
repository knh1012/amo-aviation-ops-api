#!/usr/bin/env bash
set -euo pipefail
BASE="${BASE:-http://127.0.0.1:8090}"

curl -s "$BASE/health" | python -m json.tool
curl -s "$BASE/v1/coverage" | python -m json.tool
curl -s "$BASE/v1/snapshot?icao=RKSI" | python -m json.tool
curl -s "$BASE/v1/airports/RKSI" | python -m json.tool
curl -s "$BASE/v1/warnings?start=2026-12-01&end=2026-12-10" | python -m json.tool
curl -s "$BASE/v1/takeoff/RKSI" | python -m json.tool
curl -s "$BASE/v1/bulletins/airport_weather?icao=RKRR&include_text=false" | python -m json.tool
curl -s "$BASE/v1/bulletins/airline_traffic?include_text=false" | python -m json.tool
curl -s "$BASE/v1/bulletins/acc?include_text=false" | python -m json.tool
curl -s "$BASE/v1/bulletins/space_weather?include_text=false" | python -m json.tool
