# Transit Radio

Berlin's trains and buses, as sound, plus a dashboard that asks whether delays follow the weather.

**Live radio:** https://transit-radio.onrender.com/ (click *Start listening*)
**Live dashboard:** https://berlin-transit-delays.streamlit.app/

> Both run on free tiers that sleep when idle, so the first visit can take up to a minute while they wake up.

<!-- Add a 20-second screen recording or GIF of the radio here:
![demo](demo.gif)
-->

## What it does

The project has two parts that share one data source, the live GTFS-Realtime feed of Berlin-Brandenburg's public transit (VBB, about 7.7 MB per download, roughly 7,900 active trips).

1. **Radio.** A FastAPI service downloads the feed every 30 seconds, boils it down to a few statistics, and a Web Audio synth in the browser turns them into sound. A calm network sounds calm. When delays pile up, the music gets brighter and then uneasy, and the background shifts from blue toward red.
2. **Data pipeline and dashboard.** A collector stores one snapshot of the network, plus the current Berlin weather, in a Postgres database about every 15 minutes. A Streamlit dashboard reads that table and charts delays by hour of day, over time, by temperature, and with versus without precipitation.

## How it works

```
Radio:      VBB feed  ->  FastAPI poller (30 s)  ->  /snapshot (JSON)  ->  Web Audio synth

Pipeline:   cron-job.org (every 15 min)
              -> GitHub API triggers a GitHub Actions workflow
              -> collector.py: VBB feed + Open-Meteo weather
              -> Neon (serverless Postgres)
              -> Streamlit dashboard (read-only database login)
```

| File | Purpose |
|---|---|
| `server.py`, `index.html` | The radio: API service and browser synth |
| `collector.py` | Fetches one snapshot (delay statistics and weather) and inserts a row |
| `setup_db.py` | Creates the `snapshots` table and runs a write/read test |
| `backfill_weather.py` | Fills in weather for rows where the weather call failed |
| `dashboard/app.py` | The Streamlit dashboard |
| `test_readonly.py` | Checks that the dashboard's database login can read but not write |
| `.github/workflows/collect.yml` | The collection workflow |

### Metrics

- **Active trips:** trip updates in the feed at that moment
- **Average delay** and **90th percentile delay:** from the first arrival delay of each trip, in seconds
- **Share late:** the percentage of trips more than 5 minutes late

### Design decisions

- **Percentile instead of maximum.** One stuck trip was over 90 minutes late and would dominate any metric built on the maximum. The 90th percentile reflects the network as a whole.
- **Never overwrite good data with bad.** The feed occasionally returns empty or partial responses. Both the radio and the collector reject those, and the radio keeps the last good snapshot and shows its age. The dashboard also excludes readings with less than half the typical number of trips and says how many it dropped.
- **Measured the scheduler, then replaced it.** GitHub's built-in schedule produced only 5 runs in about two days instead of roughly 190, with gaps of up to 18 hours. An external timer (cron-job.org) now triggers the workflow through GitHub's API every 15 minutes, and the built-in schedule remains as a backup.
- **Custom User-Agent.** The feed's server returns 403 to the default Python `requests` User-Agent, so the clients identify themselves.
- **Weather is optional, and recoverable.** The weather API can rate limit shared cloud IPs. The collector retries and then stores the transit data anyway, and `backfill_weather.py` fills gaps later from the hourly history.
- **Least privilege.** The public dashboard connects with a Postgres login that has `SELECT` on one table. `test_readonly.py` confirms that writes are refused.

## Running it locally

Requires Python 3.9+.

```bash
git clone https://github.com/Sunidhi2043/transit-radio.git
cd transit-radio
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
```

**Radio:**

```bash
python -m pip install -r requirements.txt
python -m uvicorn server:app --reload
```

Open http://127.0.0.1:8000/ and click *Start listening*.

**Collector and dashboard** need a Postgres database (a free Neon project works). Put its connection string in a `.env` file:

```
DATABASE_URL=postgresql://user:password@host/dbname?sslmode=require
```

```bash
python -m pip install -r requirements-collector.txt
python setup_db.py          # creates the table
python collector.py         # stores one snapshot

python -m pip install -r dashboard/requirements.txt
python -m streamlit run dashboard/app.py
```

## Limitations and next steps

- The data collection started on 29 November 2026, so early charts rest on few readings. Bars show the number of readings (`n`), and small-`n` bars should not be trusted.
- The rain versus dry comparison does not yet control for time of day, which affects delays too. With more data, the fix is to compare readings within the same hour of day.
- The VBB feed has trip updates but no vehicle positions, so the analysis covers delays and trip counts, not geography.
- The Open-Meteo precipitation value may include snow, and the dashboard currently labels it "Rain".
- Ideas: replay "yesterday's rush hour" on the radio from stored snapshots, and stream the audio from a server so it runs as an always-on station.

## Data

Transit data: Verkehrsverbund Berlin-Brandenburg (VBB), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Weather data: [Open-Meteo](https://open-meteo.com/), licensed under CC BY 4.0.