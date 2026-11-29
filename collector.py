import os
import sys
import time

import psycopg
import requests
from dotenv import load_dotenv
from google.transit import gtfs_realtime_pb2

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
FEED_URL = os.getenv("TRANSIT_FEED_URL", "https://production.gtfsrt.vbb.de/data")
LATE_THRESHOLD = 300  # seconds; 5+ minutes counts as "badly late"
HEADERS = {"User-Agent": "transit-radio-collector/0.1 (personal project)"}

# Berlin city centre
LAT, LON = 52.52, 13.41
WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast"
    f"?latitude={LAT}&longitude={LON}&current=temperature_2m,precipitation"
)


def fetch_transit():
    resp = requests.get(FEED_URL, headers=HEADERS, timeout=30)
    print(f"feed response: status={resp.status_code}, bytes={len(resp.content)}")
    resp.raise_for_status()
    if resp.status_code != 200 or len(resp.content) == 0:
        return None

    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(resp.content)

    trips = 0
    delays = []
    for e in feed.entity:
        if e.HasField("trip_update"):
            trips += 1
            for stu in e.trip_update.stop_time_update:
                if stu.HasField("arrival") and stu.arrival.HasField("delay"):
                    delays.append(stu.arrival.delay)
                    break

    if trips == 0 or not delays:
        return None

    ordered = sorted(delays)
    late = [d for d in delays if d > LATE_THRESHOLD]
    return {
        "active_trips": trips,
        "trips_with_delay": len(delays),
        "avg_delay": round(sum(delays) / len(delays), 1),
        "p90_delay": ordered[int(len(ordered) * 0.9)],
        "pct_late": round(100 * len(late) / len(delays), 1),
    }


def fetch_weather():
    # Weather is a bonus: if every attempt fails, we still keep the transit reading.
    for attempt, wait in enumerate([0, 10, 30], start=1):
        if wait:
            time.sleep(wait)
        try:
            resp = requests.get(WEATHER_URL, headers=HEADERS, timeout=15)
            if resp.status_code == 429:
                print(f"weather rate limited (attempt {attempt} of 3)")
                continue
            resp.raise_for_status()
            current = resp.json()["current"]
            return current["temperature_2m"], current["precipitation"]
        except Exception as err:
            print(f"weather fetch failed (attempt {attempt} of 3): {err}")
    return None, None


def main():
    if not DATABASE_URL:
        sys.exit("DATABASE_URL is missing.")

    transit = fetch_transit()
    if transit is None:
        print("feed returned no usable data; skipping this sample")
        return

    temperature, precipitation = fetch_weather()

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO snapshots
                    (active_trips, trips_with_delay, avg_delay, p90_delay,
                     pct_late, temperature_c, precipitation_mm)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id, taken_at
                """,
                (
                    transit["active_trips"],
                    transit["trips_with_delay"],
                    transit["avg_delay"],
                    transit["p90_delay"],
                    transit["pct_late"],
                    temperature,
                    precipitation,
                ),
            )
            row_id, taken_at = cur.fetchone()
            cur.execute("SELECT count(*) FROM snapshots")
            total = cur.fetchone()[0]

    print(f"saved row {row_id} at {taken_at} | {transit} | temp={temperature}C rain={precipitation}mm")
    print(f"rows in table: {total}")


if __name__ == "__main__":
    main()