"""
Feature 5 — Smart Money insider trading panel (SEC Form 4 via Finnhub).

get_insider_activity(symbol) is daily-cached per symbol using the InsiderCache
table (same pattern as candle_cache — see candles.py). Only transactionCode
"P" (open-market purchase) and "S" (open-market sale) count; every other code
(grants, awards, option exercises) is routine compensation, not conviction,
and is ignored.

Live fetches are paced with time.sleep(0.1) between calls (GG7) — well under
Finnhub's free-tier 60 calls/min, and the scanner only calls this for its top
20 results, so a scan never exceeds 20 live Finnhub calls.

The entire public function is wrapped in try/except: any failure (missing
key, network error, bad response, parse error) returns None rather than
raising, so a Finnhub outage can never crash a scan.
"""

import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import InsiderCache

load_dotenv(Path(__file__).resolve().parent / ".env")

CENTRAL_TZ = ZoneInfo("America/Chicago")

_live_fetch_count = 0
_key_warned = False


def _today_str() -> str:
    return datetime.now(CENTRAL_TZ).strftime("%Y-%m-%d")


def _fetch_insider_summary(symbol: str) -> dict | None:
    """Live Finnhub fetch + P/S summarization. None on missing key, non-200,
    or any exception."""
    global _key_warned
    key = os.getenv("FINNHUB_API_KEY", "")
    if not key:
        if not _key_warned:
            print("[smart_money] FINNHUB_API_KEY not set — insider data unavailable")
            _key_warned = True
        return None

    to_d = date.today()
    from_d = to_d - timedelta(days=30)
    r = requests.get(
        "https://finnhub.io/api/v1/stock/insider-transactions",
        params={"symbol": symbol, "from": from_d.isoformat(),
                "to": to_d.isoformat(), "token": key},
        timeout=15,
    )
    if r.status_code != 200:
        print(f"[smart_money] {symbol}: Finnhub returned {r.status_code}")
        return None

    rows = r.json().get("data", [])
    buys = [t for t in rows if t.get("transactionCode") == "P"]
    sells = [t for t in rows if t.get("transactionCode") == "S"]

    buy_shares = sum(abs(t.get("change") or 0) for t in buys)
    sell_shares = sum(abs(t.get("change") or 0) for t in sells)

    last_buy = None
    if buys:
        latest = max(buys, key=lambda t: t.get("transactionDate", ""))
        last_buy = {
            "name": latest.get("name", "?"),
            "date": latest.get("transactionDate", "?"),
            "shares": abs(latest.get("change") or 0),
        }

    return {
        "insider_buys_30d": len(buys),
        "insider_sells_30d": len(sells),
        "net_shares_30d": buy_shares - sell_shares,
        "last_buy": last_buy,
    }


def get_insider_activity(symbol: str) -> dict | None:
    """Daily-cached SEC Form 4 insider summary for `symbol`. Returns None on
    any failure — the scanner treats that as 'no smart money data available'."""
    global _live_fetch_count
    try:
        today = _today_str()
        db = SessionLocal()
        try:
            row = db.query(InsiderCache).filter(InsiderCache.symbol == symbol).first()
            if row and row.is_fresh(today):
                return row.payload()

            if _live_fetch_count > 0:
                time.sleep(0.1)
            _live_fetch_count += 1
            payload = _fetch_insider_summary(symbol)
            if payload is None:
                return None

            if row is None:
                row = InsiderCache(symbol=symbol)
                db.add(row)
            row.set_payload(payload, today)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                row = db.query(InsiderCache).filter(InsiderCache.symbol == symbol).first()
                row.set_payload(payload, today)
                db.commit()
            return payload
        finally:
            db.close()
    except Exception as e:
        print(f"[smart_money] get_insider_activity({symbol}) failed: {e}")
        return None
