"""
Feature 4 — universe loading for the two-stage scan funnel.
load_universe() reads backend/data/universe.json (450 tickers spanning the
S&P 500/400/600, built by scripts/build_universe.py per addendum A12).
Falls back to OLD_UNIVERSE — the original hardcoded 50-ticker list, still
used elsewhere via mock_data.STOCK_UNIVERSE (not dead code) — if that file
is missing or corrupt.
"""

import json
from pathlib import Path

from mock_data import STOCK_UNIVERSE as OLD_UNIVERSE

_UNIVERSE_PATH = Path(__file__).parent / "data" / "universe.json"


def load_universe() -> list[str]:
    """Returns the day's scan universe: tickers from data/universe.json, or
    the OLD_UNIVERSE fallback (with a warning) if that file is missing,
    unreadable, or has no symbols."""
    try:
        data = json.loads(_UNIVERSE_PATH.read_text())
        symbols = data.get("symbols")
        if not symbols:
            raise ValueError("no symbols key in universe.json")
        return symbols
    except Exception as e:
        fallback = [s[0] for s in OLD_UNIVERSE]
        print(f"[universe] WARNING: failed to load {_UNIVERSE_PATH} ({e}) "
              f"— falling back to OLD_UNIVERSE ({len(fallback)} tickers)")
        return fallback


def get_volume_movers() -> list[str]:
    """Optional: today's top-volume movers from Schwab, to merge into the
    scan universe. Returns [] (skip silently) on any error or empty
    response — this is a nice-to-have, never a scan blocker."""
    try:
        from schwab_client import get_movers
        movers = get_movers("EQUITY_ALL", sort="VOLUME", frequency=0)
        if not movers:
            return []
        symbols = [m["symbol"] for m in movers if m.get("symbol")]
        print(f"[universe] volume movers: {len(symbols)} symbols")
        return symbols
    except Exception as e:
        print(f"[universe] get_volume_movers failed (skipping): {e}")
        return []
