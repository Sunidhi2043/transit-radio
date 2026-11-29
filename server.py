import asyncio
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import requests
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from google.transit import gtfs_realtime_pb2

load_dotenv()
FEED_URL = os.getenv("TRANSIT_FEED_URL", "https://production.gtfsrt.vbb.de/data")
API_KEY = os.getenv("TRANSIT_API_KEY")
POLL_SECONDS = 30
LATE_THRESHOLD = 300  # seconds; 5+ minutes counts as "badly late"
INDEX_PATH = Path(__file__).parent / "index.html"

snapshot = {"ready": False}


def fetch_snapshot():
    headers = {"User-Agent": "transit-radio/0.1 (personal project)"}
    if API_KEY:
        headers["Authorization"] = API_KEY
    resp = requests.get(FEED_URL, headers=headers, timeout=30)
    print(f"feed response: status={resp.status_code}, bytes={len(resp.content)}")
    resp.raise_for_status()

    if resp.status_code != 200 or len(resp.content) == 0:
        raise ValueError(
            f"feed returned no data (status {resp.status_code}, {len(resp.content)} bytes)"
        )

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

    if trips == 0:
        raise ValueError("feed parsed but contained no trip updates")

    ordered = sorted(delays)
    p90 = ordered[int(len(ordered) * 0.9)] if ordered else 0
    late = [d for d in delays if d > LATE_THRESHOLD]
    return {
        "ready": True,
        "timestamp": int(time.time()),
        "active_trips": trips,
        "trips_with_delay": len(delays),
        "avg_delay": round(sum(delays) / len(delays), 1) if delays else 0,
        "p90_delay": p90,
        "pct_late": round(100 * len(late) / len(delays), 1) if delays else 0,
    }


async def poll_loop():
    global snapshot
    while True:
        try:
            snapshot = await asyncio.to_thread(fetch_snapshot)
            print("updated:", snapshot)
        except Exception as err:
            # keep the last good snapshot; its timestamp keeps ageing so the page shows it
            print("fetch failed:", err)
        await asyncio.sleep(POLL_SECONDS)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(poll_loop())
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])


@app.get("/snapshot")
def get_snapshot():
    return snapshot


@app.get("/")
def index():
    return FileResponse(INDEX_PATH)