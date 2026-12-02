import os

import psycopg
from dotenv import load_dotenv

load_dotenv()
url = os.getenv("DATABASE_URL_READONLY")
if not url:
    raise SystemExit("DATABASE_URL_READONLY is missing in .env")

with psycopg.connect(url) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM snapshots")
        print("read works, rows:", cur.fetchone()[0])

        try:
            cur.execute("DELETE FROM snapshots WHERE id = -1")
            print("PROBLEM: this login can write. Do not deploy with it.")
        except Exception as err:
            print("write correctly blocked:", str(err).splitlines()[0])