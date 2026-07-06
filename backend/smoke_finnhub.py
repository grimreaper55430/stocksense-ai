r"""
Smoke test — Finnhub SEC Form 4 insider transactions (Feature 5 prerequisite).

Run from the PROJECT ROOT:
    python backend\smoke_finnhub.py

Loads FINNHUB_API_KEY from backend/.env, pulls AAPL insider transactions for
the last 30 days, and counts open-market purchases (code "P") vs sales
(code "S"). All other transaction codes are grants/awards/option exercises —
routine compensation, NOT conviction — and are intentionally ignored.

A large cap like AAPL almost always has SOME Form 4 flow in 30 days, so an
empty result usually means the call is wrong, not the market.
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

SYMBOL = "AAPL"


def main() -> int:
    key = os.getenv("FINNHUB_API_KEY", "")
    if not key:
        print("FAIL: FINNHUB_API_KEY not found in backend/.env")
        print("Free key: https://finnhub.io/register")
        return 1

    to_d = date.today()
    from_d = to_d - timedelta(days=30)
    r = requests.get(
        "https://finnhub.io/api/v1/stock/insider-transactions",
        params={"symbol": SYMBOL, "from": from_d.isoformat(),
                "to": to_d.isoformat(), "token": key},
        timeout=15,
    )
    print(f"status: {r.status_code}  ({SYMBOL}, {from_d} → {to_d})")
    if r.status_code == 401:
        print("FAIL: 401 — bad API key.")
        return 1
    if r.status_code == 429:
        print("FAIL: 429 — rate limited (free tier is 60 calls/min). Wait and retry.")
        return 1
    if r.status_code != 200:
        print(f"FAIL: body starts: {r.text[:300]}")
        return 1

    rows = r.json().get("data", [])
    purchases = [t for t in rows if t.get("transactionCode") == "P"]
    sales = [t for t in rows if t.get("transactionCode") == "S"]
    other = len(rows) - len(purchases) - len(sales)

    print(f"total filings: {len(rows)} | P (open-market buys): {len(purchases)} "
          f"| S (sales): {len(sales)} | other codes ignored: {other}")

    for label, group in (("BUY ", purchases[:5]), ("SELL", sales[:5])):
        for t in group:
            print(f"  {label} {t.get('name','?'):<30} {t.get('transactionDate','?')} "
                  f"{abs(t.get('change', 0)):>10,} sh @ ${t.get('transactionPrice', 0)}")

    if not rows:
        print("WARN: zero filings for AAPL in 30 days is unusual — "
              "double-check the endpoint/params before trusting this.")
    else:
        print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
