"""
Feature 1 — Schwab daily candle fetching with a persistent, daily-cached
fallback ladder (GG2):
  1. today's CandleCache row (America/Chicago date) -> "cache"
  2. fresh Schwab fetch succeeds -> upsert the cache row -> "schwab"
  3. fetch fails but a stale cache row exists -> "stale" (one warning)
  4. nothing at all -> get_mock_candles() -> "mock"

Live fetches are paced with time.sleep(0.5) between calls (GG7) — the sleep
only fires around an actual live Schwab call, never on a cache/stale/mock
hit, so a fully-warm scan of 50 tickers stays fast. Uses the shared
SessionLocal session pattern (GG8) — never opens raw sqlite3.
"""

import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import CandleCache
from schwab_client import get_price_history

CENTRAL_TZ = ZoneInfo("America/Chicago")

_stale_warned: set[str] = set()
_live_fetch_count = 0

warm_status = {"done": 0, "total": 0, "warming": False}
_warm_started = False


def _today_str() -> str:
    return datetime.now(CENTRAL_TZ).strftime("%Y-%m-%d")


def fetch_price_history(symbol: str) -> list[dict] | None:
    """Live Schwab fetch: ~6 months of daily candles. None on non-200,
    empty:true, or any exception."""
    try:
        data = get_price_history(symbol, interval="6M", aggregation="1D")
        if not data or not data.get("candles"):
            return None
        return data["candles"]
    except Exception as e:
        print(f"[candles] fetch_price_history({symbol}) failed: {e}")
        return None


def get_mock_candles(symbol: str) -> list[dict]:
    from mock_data import _generate_daily_candles
    return _generate_daily_candles(symbol, 130)


def get_candles(symbol: str) -> tuple[list[dict], str]:
    """Fallback ladder described in the module docstring. Always returns a
    non-empty candle list and a source tag: 'cache' | 'schwab' | 'stale' | 'mock'."""
    global _live_fetch_count
    today = _today_str()
    db = SessionLocal()
    try:
        row = db.query(CandleCache).filter(CandleCache.symbol == symbol).first()
        if row and row.is_fresh(today):
            return row.candles(), "cache"

        if _live_fetch_count > 0:
            time.sleep(0.5)
        _live_fetch_count += 1
        candles = fetch_price_history(symbol)

        if candles:
            if row is None:
                row = CandleCache(symbol=symbol)
                db.add(row)
            row.set_candles(candles, today)
            try:
                db.commit()
            except IntegrityError:
                # Warm-up thread and a live request both raced to insert the
                # same new symbol — the loser rolls back and updates instead.
                db.rollback()
                row = db.query(CandleCache).filter(CandleCache.symbol == symbol).first()
                row.set_candles(candles, today)
                db.commit()
            return candles, "schwab"

        if row:
            if symbol not in _stale_warned:
                print(f"[candles] WARNING: serving stale candles for {symbol} "
                      f"(last fetched {row.fetched_date})")
                _stale_warned.add(symbol)
            return row.candles(), "stale"

        return get_mock_candles(symbol), "mock"
    finally:
        db.close()


def warm_cache(symbols: list[str]) -> None:
    """Runs in a daemon thread: pre-fetches candles for every symbol so the
    first real scan of the day hits a warm cache."""
    warm_status["total"] = len(symbols)
    warm_status["done"] = 0
    warm_status["warming"] = True
    for symbol in symbols:
        try:
            get_candles(symbol)
        except Exception as e:
            print(f"[candles] warm-up failed for {symbol}: {e}")
        warm_status["done"] += 1
    warm_status["warming"] = False


def start_warm_thread(symbols: list[str]) -> None:
    """Spawns the warm-up daemon thread exactly once — guards against
    uvicorn --reload double-firing startup work (A11)."""
    global _warm_started
    if _warm_started:
        return
    _warm_started = True
    threading.Thread(target=warm_cache, args=(symbols,), daemon=True).start()
