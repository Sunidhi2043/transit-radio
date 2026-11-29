Transit Radio

Berlin's trains and buses, as sound.

Live demo: https://transit-radio.onrender.com/ (click Start listening)

The demo runs on a free tier that sleeps when idle, so the first visit can take up to a minute while it wakes up and fetches fresh data.

<!-- Add a 20-second screen recording or GIF here, with sound if you can host a video: ![demo](demo.gif) -->
What it does

Every 30 seconds, a small backend downloads Berlin-Brandenburg's live public transit feed (about 7.7 MB of GTFS-Realtime data, roughly 7,900 active trips), boils it down to a few statistics, and serves them as JSON. A web page polls those numbers and turns them into sound in real time using the browser's Web Audio API.

A calm network sounds calm. When delays pile up, the music gets brighter, then uneasy.

Network signal	What you hear / see
Number of active trips	Note rate: a busier network plays faster (scaled to the range seen during the session)
90th percentile delay	How open the drone's low-pass filter is: more delay, harsher and brighter tone
Share of trips more than 5 minutes late	One drone voice drifts out of tune, wrong notes creep into the melody, and the background shifts from blue toward red

The page also shows the raw numbers and how many seconds ago the data was fetched.

How it works
VBB GTFS-Realtime feed  -->  FastAPI poller (every 30 s)  -->  /snapshot (JSON)  -->  Web Audio synth in the browser
server.py: FastAPI app. A background task fetches and parses the protobuf feed, computes active trips, average delay, 90th percentile delay and the share of badly late trips, and keeps the latest snapshot in memory. It also serves the page.
index.html: single self-contained page. Polls /snapshot every 5 seconds and drives the synth (a drone of detuned oscillators through a low-pass filter, plus plucked notes from a pentatonic scale, with a feedback delay for atmosphere).
fetch.py: standalone script for checking that the feed is reachable and parsing correctly.
Design decisions
Percentile instead of maximum. The raw maximum delay in the feed was over 90 minutes (a single stuck trip), which would dominate any sound mapping. The 90th percentile reflects the network as a whole.
Never overwrite good data with bad. The feed occasionally returns empty or partial responses. The server rejects those, keeps the last good snapshot, and logs the status and size of every response. The page shows the snapshot's age so stale data is visible.
Adaptive tempo range. The number of active trips varies between feed responses, so tempo is scaled to the range seen during the session instead of hard-coded limits.
Custom User-Agent. The feed's server returns 403 to the default Python requests User-Agent, so the poller identifies itself.
Run it locally

Requires Python 3.9+.

bash
git clone https://github.com/Sunidhi2043/transit-radio.git
cd transit-radio
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m uvicorn server:app --reload

Open http://127.0.0.1:8000/ and click Start listening (browsers block audio until you interact with the page).

Optional: put TRANSIT_FEED_URL in a .env file to use a different GTFS-Realtime trip-updates feed. The default is the VBB feed.

Deploy

Deployed on Render as a Python web service:

Build command: pip install -r requirements.txt
Start command: uvicorn server:app --host 0.0.0.0 --port $PORT
Limitations and ideas
The VBB feed contains trip updates but no vehicle positions, so the sound reflects delays and trip counts, not geography.
Snapshots are held in memory only. A next step is storing them over time so the page can replay "yesterday's rush hour" in 30 seconds.
Streaming the audio from the server (for example through Icecast) would let it run as a true always-on radio station.
Data

Realtime data: Verkehrsverbund Berlin-Brandenburg (VBB), licensed under CC BY 4.0.
