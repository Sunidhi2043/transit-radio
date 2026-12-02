import os
import time
from datetime import timezone

import psycopg
import requests
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise SystemExit("DATABASE_URL is missing. Add it to your .env file.")

LAT, LON = 52.52, 13.41   # Berlin city centre, same as the collector
PAST_DAYS = 7             # the API allows up to 92; must cover your oldest empty row

URL = (
    "https://api.open-meteo.com/v1/forecast"
    f"?latitude={LAT}&longitude={LON}"
    "&hourly=temperature_2m,precipitation"
    f"&past_days={PAST_DAYS}&forecast_days=1&timezone=GMT"
)
HEADERS = {"User-Agent": "transit-radio-backfill/0.1 (personal project)"}


def fetch_hourly():
    for attempt, wait in enumerate([0, 10, 30], start=1):
        if wait:
            time.sleep(wait)
        resp = requests.get(URL, headers=HEADERS, timeout=30)
        if resp.status_code == 429:
            print(f"rate limited (attempt {attempt} of 3)")
            continue
        resp.raise_for_status()
        hourly = resp.json()["hourly"]
        return {
            t: (temp, rain)
            for t, temp, rain in zip(
                hourly["time"], hourly["temperature_2m"], hourly["precipitation"]
            )
        }
    raise SystemExit("Open-Meteo kept rate limiting us. Try again in a few minutes.")


weather = fetch_hourly()
print(f"downloaded {len(weather)} hourly weather values")

updated = 0
skipped = 0
with psycopg.connect(DATABASE_URL) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT id, taken_at FROM snapshots WHERE temperature_c IS NULL")
        rows = cur.fetchall()
        print(f"{len(rows)} rows are missing weather")

        for row_id, taken_at in rows:
            key = taken_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:00")
            if key not in weather or weather[key][0] is None:
                skipped += 1
                continue
            temp, rain = weather[key]
            cur.execute(
                "UPDATE snapshots SET temperature_c = %s, precipitation_mm = %s WHERE id = %s",
                (temp, rain, row_id),
            )
            updated += 1

print(f"filled in {updated} rows, skipped {skipped} (no weather value for that hour)")