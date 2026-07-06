r"""
Smoke test — Polygon.io ticker news (Feature 6 prerequisite).

Run from the PROJECT ROOT:
    python backend\smoke_polygon.py

Loads POLYGON_API_KEY from backend/.env and fetches the 5 latest AAPL
headlines. Free "Basic" tier is a HARD 5 calls/minute — if you see 429,
wait a full minute (the app enforces 13s between calls; this script is
a single call so it should never trip the limit by itself).
"""

import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

SYMBOL = "AAPL"


def main() -> int:
    key = os.getenv("POLYGON_API_KEY", "")
    if not key:
        print("FAIL: POLYGON_API_KEY not found in backend/.env")
        print("Free key: https://polygon.io (the $0 'Basic' tier)")
        return 1

    r = requests.get(
        "https://api.polygon.io/v2/reference/news",
        params={"ticker": SYMBOL, "limit": 5, "order": "desc",
                "sort": "published_utc", "apiKey": key},
        timeout=15,
    )
    print(f"status: {r.status_code}  ({SYMBOL}, latest 5)")
    if r.status_code == 401:
        print("FAIL: 401 — bad API key.")
        return 1
    if r.status_code == 429:
        print("FAIL: 429 — rate limited (5 calls/min hard cap). Wait 60s and retry.")
        return 1
    if r.status_code != 200:
        print(f"FAIL: body starts: {r.text[:300]}")
        return 1

    results = r.json().get("results", [])
    if not results:
        print("WARN: 200 but zero articles for AAPL — unusual; inspect the raw response.")
        return 1

    for a in results:
        pub = (a.get("publisher") or {}).get("name", "?")
        print(f"  [{a.get('published_utc', '?')}] {pub}")
        print(f"    {a.get('title', '?')}")
        print(f"    id={a.get('id', '?')}")
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
