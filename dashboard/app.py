import os

import pandas as pd
import plotly.express as px
import psycopg
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
st.set_page_config(page_title="Berlin transit delays", layout="wide")


def get_database_url():
    try:
        return st.secrets["DATABASE_URL"]  # used when deployed on Streamlit Cloud
    except Exception:
        return os.getenv("DATABASE_URL")  # used locally, from your .env file


@st.cache_data(ttl=300)
def load_data(url):
    with psycopg.connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT taken_at, active_trips, trips_with_delay, avg_delay,
                       p90_delay, pct_late, temperature_c, precipitation_mm
                FROM snapshots
                ORDER BY taken_at
                """
            )
            cols = [d.name for d in cur.description]
            rows = cur.fetchall()
    df = pd.DataFrame(rows, columns=cols)
    df["taken_at"] = pd.to_datetime(df["taken_at"], utc=True).dt.tz_convert("Europe/Berlin")
    df["hour"] = df["taken_at"].dt.hour
    return df


url = get_database_url()
if not url:
    st.error("DATABASE_URL is missing. Add it to your .env file.")
    st.stop()

raw = load_data(url)
if raw.empty:
    st.warning("No snapshots in the database yet.")
    st.stop()

# The feed sometimes returns partial snapshots (far fewer trips than usual).
# Drop readings with less than half the typical number of active trips.
median_trips = raw["active_trips"].median()
df = raw[raw["active_trips"] >= 0.5 * median_trips].copy()
dropped = len(raw) - len(df)

st.title("Berlin transit delays")
st.caption(
    "Live GTFS-Realtime data from VBB, sampled about every 15 minutes. "
    "Times are Berlin local time."
)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Snapshots used", len(df), help=f"{dropped} partial snapshots excluded")
c2.metric("Average delay", f"{df['avg_delay'].mean():.1f} s")
c3.metric("Trips over 5 min late", f"{df['pct_late'].mean():.1f} %")
c4.metric("Data since", df["taken_at"].min().strftime("%d %b %Y"))
c5.metric(
    "Latest snapshot",
    df["taken_at"].max().strftime("%d %b, %H:%M"),
    help="Berlin local time. The page refreshes its data every 5 minutes.",
)

st.caption(
    "Early results: charts sharpen as data accumulates. "
    "Bars with a small n (number of readings) are not reliable yet."
)

left, right = st.columns(2)

# 1. Delay by hour of day
by_hour = (
    df.groupby("hour")
    .agg(avg_delay=("avg_delay", "mean"), n=("avg_delay", "size"))
    .reset_index()
)
fig = px.bar(
    by_hour, x="hour", y="avg_delay", hover_data=["n"],
    labels={"hour": "Hour of day", "avg_delay": "Average delay (s)"},
    title="Average delay by hour of day",
)
left.plotly_chart(fig, width="stretch")

# 2. Delay over time
fig = px.line(
    df, x="taken_at", y="avg_delay",
    labels={"taken_at": "Time", "avg_delay": "Average delay (s)"},
    title="Average delay over time",
)
right.plotly_chart(fig, width="stretch")

left2, right2 = st.columns(2)

# 3. Delay by temperature band
weather_df = df.dropna(subset=["temperature_c"]).copy()
weather_df["temp_band"] = pd.cut(
    weather_df["temperature_c"],
    bins=[-50, 0, 5, 10, 15, 20, 50],
    labels=["below 0", "0 to 5", "5 to 10", "10 to 15", "15 to 20", "above 20"],
)
by_temp = (
    weather_df.groupby("temp_band", observed=True)
    .agg(avg_delay=("avg_delay", "mean"), n=("avg_delay", "size"))
    .reset_index()
)
fig = px.bar(
    by_temp, x="temp_band", y="avg_delay", hover_data=["n"],
    labels={"temp_band": "Temperature (°C)", "avg_delay": "Average delay (s)"},
    title="Average delay by temperature",
)
left2.plotly_chart(fig, width="stretch")

# 4. Rain versus dry
weather_df["conditions"] = (weather_df["precipitation_mm"].fillna(0) > 0).map(
    {True: "Rain", False: "Dry"}
)
by_rain = (
    weather_df.groupby("conditions")
    .agg(avg_delay=("avg_delay", "mean"), n=("avg_delay", "size"))
    .reset_index()
)
fig = px.bar(
    by_rain, x="conditions", y="avg_delay", hover_data=["n"],
    labels={"conditions": "", "avg_delay": "Average delay (s)"},
    title="Rain versus dry",
)
right2.plotly_chart(fig, width="stretch")
st.caption(
    "Rain versus dry does not yet account for time of day, which affects delays too. "
    "With more data we can compare like with like."
)

with st.expander("Show the data"):
    st.dataframe(df.sort_values("taken_at", ascending=False), width="stretch")
