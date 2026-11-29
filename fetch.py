import requests
from google.transit import gtfs_realtime_pb2

FEED_URL = "https://production.gtfsrt.vbb.de/data"
HEADERS = {"User-Agent": "transit-radio/0.1 (personal project)"}

resp = requests.get(FEED_URL, headers=HEADERS, timeout=30)
print("status:       ", resp.status_code)
print("content-type: ", resp.headers.get("content-type"))
print("bytes:        ", len(resp.content))

if resp.status_code != 200 or len(resp.content) == 0:
    print("\nThe feed returned no data. Nothing to parse.")
    raise SystemExit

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

avg = sum(delays) / len(delays) if delays else None
print("entities:     ", len(feed.entity))
print("trip updates: ", trips)
print("with delay:   ", len(delays))
print("avg delay:    ", avg)