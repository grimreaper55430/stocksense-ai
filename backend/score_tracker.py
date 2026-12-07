"""
Recommendation R3 — AI Score Accountability Tracker.

fill_missing_returns() runs once in a daemon thread at startup (same pattern
as candles.warm_cache — A11): for every ScoreHistory row whose scan date is
at least 5 trading days old and still unfilled, fetch the current price and
record it as the forward 5-day price/return. Builds its own SessionLocal
(GG8) — never touches a request's session.

Price lookup prefers schwab_client.get_quote(); if that fails, falls back to
the candle cache's latest close (GG2 spirit) rather than leaving the row
unfilled until the next process restart. Live get_quote calls are paced with
time.sleep (GG7), mirroring smart_money.py.

get_accuracy_buckets() powers GET /api/scores/accuracy — buckets filled rows
by ai_score into ranges and averages forward_return_pct per range.
"""

import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from database import SessionLocal
from models import ScoreHistory
from schwab_client import get_quote
from candles import get_candles

CENTRAL_TZ = ZoneInfo("America/Chicago")

TRADING_DAYS_TO_FILL = 5
MIN_FILLED_FOR_CHART = 20
SCORE_BUCKETS = [("1-3", 1.0, 4.0), ("4-5", 4.0, 6.0), ("6-7", 6.0, 8.0), ("8-10", 8.0, 10.0)]

_live_fetch_count = 0


def _today_str() -> str:
    return datetime.now(CENTRAL_TZ).strftime("%Y-%m-%d")


def _trading_days_ago(n: int) -> str:
    """Steps back n weekdays (Mon-Fri) from today, America/Chicago. Ignores
    market holidays — same crude weekday approximation mock_data.py uses
    elsewhere; good enough for a 5-day fill-eligibility cutoff."""
    d = datetime.now(CENTRAL_TZ).date()
    remaining = n
    while remaining > 0:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            remaining -= 1
    return d.strftime("%Y-%m-%d")


def fill_missing_returns() -> int:
    """Fills forward_price_5d/forward_return_pct for eligible ScoreHistory
    rows. Returns the count of rows filled."""
    global _live_fetch_count
    cutoff = _trading_days_ago(TRADING_DAYS_TO_FILL)
    db = SessionLocal()
    filled = 0
    try:
        rows = (
            db.query(ScoreHistory)
            .filter(ScoreHistory.forward_price_5d.is_(None), ScoreHistory.date <= cutoff)
            .all()
        )
        if not rows:
            print("[score_tracker] no score_history rows due for fill")
            return 0

        print(f"[score_tracker] filling forward returns for {len(rows)} score_history row(s)")
        for row in rows:
            try:
                if _live_fetch_count > 0:
                    time.sleep(0.2)
                _live_fetch_count += 1
                quote = get_quote(row.symbol)
                price = quote.get("price") if quote else None
                if not price:
                    candles, _ = get_candles(row.symbol)
                    price = candles[-1]["close"] if candles else None
                if not price:
                    print(f"[score_tracker] no price available for {row.symbol}, will retry next run")
                    continue
                row.fill_forward(price)
                filled += 1
            except Exception as e:
                print(f"[score_tracker] failed to fill {row.symbol} {row.date}: {e}")
                continue
        db.commit()
    finally:
        db.close()

    print(f"[score_tracker] filled {filled} score_history row(s)")
    return filled


def get_accuracy_buckets(db) -> dict:
    """Buckets filled ScoreHistory rows by ai_score and averages
    forward_return_pct within each bucket."""
    rows = db.query(ScoreHistory).filter(ScoreHistory.forward_return_pct.isnot(None)).all()

    buckets = []
    for label, lo, hi in SCORE_BUCKETS:
        is_last = label == SCORE_BUCKETS[-1][0]
        in_bucket = []
        for r in rows:
            in_range = (lo <= r.ai_score <= hi) if is_last else (lo <= r.ai_score < hi)
            if in_range:
                in_bucket.append(r.forward_return_pct)
        buckets.append({
            "score_range": label,
            "avg_return": round(sum(in_bucket) / len(in_bucket), 2) if in_bucket else None,
            "count": len(in_bucket),
        })

    total_filled = len(rows)
    message = (
        f"Need at least {MIN_FILLED_FOR_CHART} filled scores for meaningful data "
        f"(have {total_filled})."
        if total_filled < MIN_FILLED_FOR_CHART else None
    )
    return {"buckets": buckets, "total_filled": total_filled, "message": message}
