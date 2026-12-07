"""Feature 3 — stock search: live Schwab quote + AI snapshot for one ticker."""

import re

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from schwab_client import get_full_quote
from candles import get_candles
from indicators import compute_all_indicators
from prompts import STOCK_SNAPSHOT_PROMPT, render
from ai_client import call_claude_text

router = APIRouter()

_SYMBOL_RE = re.compile(r"^[A-Z]{1,5}([./-][A-Z]{1,2})?$")


def _swap_separator(symbol: str) -> str | None:
    """BRK.B <-> BRK/B — Schwab is strict about which one it recognizes."""
    if "." in symbol:
        return symbol.replace(".", "/")
    if "/" in symbol:
        return symbol.replace("/", ".")
    return None


def _format_volume(volume: int) -> str:
    if volume >= 1_000_000:
        return f"{volume / 1_000_000:.1f}M"
    if volume >= 1_000:
        return f"{volume / 1_000:.0f}K"
    return str(volume)


@router.get("/{symbol:path}")
def get_stock(symbol: str):
    """Quote + technicals + AI snapshot for one ticker. Never 500s on a bad
    symbol — invalid format is 400, unknown symbol is 404."""
    symbol = symbol.strip().upper()
    if not _SYMBOL_RE.match(symbol):
        return JSONResponse(status_code=400, content={"error": "Invalid ticker symbol"})

    raw = get_full_quote(symbol)
    if raw is None:
        alt = _swap_separator(symbol)
        if alt:
            raw = get_full_quote(alt)
            if raw:
                symbol = alt

    if raw is None:
        return JSONResponse(status_code=404, content={"error": "Symbol not found"})

    q = raw.get("quote", {}) or {}
    ref = raw.get("reference", {}) or {}
    extended = raw.get("extended", {}) or {}

    price = q.get("lastPrice") or q.get("mark") or q.get("closePrice") or extended.get("lastPrice") or 0.0
    change_pct = q.get("netPercentChange")
    volume = int(q.get("totalVolume", 0))
    high_52w = q.get("52WeekHigh") or None
    low_52w = q.get("52WeekLow") or None

    if high_52w and low_52w and high_52w != low_52w:
        range_position_pct = round(100 * (price - low_52w) / (high_52w - low_52w), 1)
        range_position_pct = max(0.0, min(100.0, range_position_pct))
    else:
        range_position_pct = None

    quote_payload = {
        "symbol": symbol,
        "name": ref.get("description") or symbol,
        "price": round(price, 2),
        "change_pct": round(change_pct, 2) if change_pct is not None else 0.0,
        "volume": volume,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "range_position_pct": range_position_pct,
    }

    candles, src = get_candles(symbol)
    indicators = compute_all_indicators(candles) if candles else {}

    data_note = None
    if src == "mock":
        data_note = "Live price history is unavailable right now — indicators below are illustrative, not real."
    elif src == "stale":
        data_note = "Indicators are from the last successful data fetch — today's refresh failed."

    prompt = render(
        STOCK_SNAPSHOT_PROMPT,
        ticker=symbol,
        name=quote_payload["name"],
        price=quote_payload["price"],
        change_pct=quote_payload["change_pct"],
        volume_str=_format_volume(volume),
        high_52w=high_52w,
        low_52w=low_52w,
        range_position_pct=range_position_pct,
        rsi=indicators.get("rsi"),
        momentum_5d=indicators.get("momentum_5d"),
        adx=indicators.get("adx"),
        obv_trend=indicators.get("obv_trend"),
        data_note=data_note,
    )
    analysis = call_claude_text(prompt, max_tokens=400)

    return {
        "quote": quote_payload,
        "indicators": indicators,
        "analysis": analysis,
        "data_source": src,
    }
