"""
Market regime detection — is it safe to be buying stocks right now?

Logic: SPY (S&P 500 ETF) vs its 200-day simple moving average.
  BULL    — SPY more than +2% above the 200-day SMA
  BEAR    — SPY more than -2% below the 200-day SMA
  CAUTION — SPY within ±2% of the 200-day SMA (could break either way)

Fallback ladder (GG2): today's cache → fresh Schwab data → stale cache
(one warning) → mock (BULL, tagged data_source="mock").

Daily-cached in market_regime_cache (see models.py), keyed by the
America/Chicago date — same pattern as candle_cache.

Never touches schwab_auth.py (GG1). SPY candles come from candles.get_candles
when Feature 1 has landed (shares its cache — the regime costs zero extra
API calls on a warmed day), otherwise directly from schwab_client.

Public API:
  get_market_regime(db, force=False) -> dict   # the /api/market/regime payload
  apply_regime_to_score(score, regime) -> (score, note_or_None)  # scanner hook
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from models import MarketRegimeCache

CENTRAL_TZ = ZoneInfo("America/Chicago")
CAUTION_BAND_PCT = 2.0   # within ±2% of the 200-day SMA = danger zone
BEAR_SCORE_CAP = 6.0     # max scanner score allowed while regime is BEAR
CAUTION_SCORE_CAP = 8.0  # max scanner score allowed while regime is CAUTION

_stale_warned_on: str | None = None  # log the stale warning once per day


# ────────────────────────────────────────────────────────── data access ───

def _today_str() -> str:
    return datetime.now(CENTRAL_TZ).strftime("%Y-%m-%d")


def _fetch_spy_closes() -> tuple[list[float] | None, str | None]:
    """
    Return (closing prices oldest→newest, source) for ~1 year of SPY dailies.
    Prefers Feature 1's cached candle pipeline; falls back to a direct
    schwab_client call if candles.py doesn't exist yet. Never raises.
    """
    # Preferred: Feature 1 cache (zero extra API calls on a warmed day)
    try:
        from candles import get_candles  # noqa: PLC0415 — optional dependency
        candles, source = get_candles("SPY")
        if candles and len(candles) >= 200:
            return [float(c["close"]) for c in candles], source or "cache"
    except ImportError:
        pass
    except Exception as e:
        print(f"[regime] candle-cache path failed: {e}")

    # Fallback: direct fetch through the shared Schwab client
    try:
        from schwab_client import get_price_history  # noqa: PLC0415
        data = get_price_history("SPY", interval="1Y", aggregation="1D")
        if data and data.get("candles") and len(data["candles"]) >= 200:
            return [float(c["close"]) for c in data["candles"]], "schwab"
    except Exception as e:
        print(f"[regime] direct SPY fetch failed: {e}")

    return None, None


# ───────────────────────────────────────────────────────── computation ───

def _sma(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    return round(sum(values[-period:]) / period, 2)


def _classify(spy_price: float, sma_200: float) -> tuple[str, float]:
    distance_pct = round((spy_price - sma_200) / sma_200 * 100, 2)
    if abs(distance_pct) <= CAUTION_BAND_PCT:
        return "CAUTION", distance_pct
    return ("BULL" if distance_pct > 0 else "BEAR"), distance_pct


def _build_message(regime: str, distance_pct: float, spy_price: float,
                   sma_50: float | None, sma_200: float) -> str:
    if regime == "BULL":
        msg = (f"Market is healthy — SPY is {abs(distance_pct):.1f}% above its "
               f"200-day average. Conditions favor buying.")
    elif regime == "BEAR":
        msg = (f"CAUTION: Market is {abs(distance_pct):.1f}% below its 200-day "
               f"average. Avoid new long positions until the market recovers.")
    else:
        side = "above" if distance_pct >= 0 else "below"
        msg = (f"Market is near a key level — SPY is only {abs(distance_pct):.1f}% "
               f"{side} its 200-day average. Trade smaller and be selective.")
    if sma_50 is not None:
        msg += (" Shorter-term trend is "
                + ("also positive (50-day average above the 200-day)."
                   if sma_50 >= sma_200
                   else "weak (50-day average below the 200-day)."))
    return msg


def _compute_fresh() -> tuple[dict, str] | None:
    """Compute today's regime from live/cached SPY candles. None on failure."""
    closes, source = _fetch_spy_closes()
    if not closes:
        return None
    sma_200 = _sma(closes, 200)
    if sma_200 is None:  # not enough history — treat as a fetch failure
        print(f"[regime] only {len(closes)} SPY closes — cannot compute 200-day SMA")
        return None
    sma_50 = _sma(closes, 50)
    spy_price = round(closes[-1], 2)
    regime, distance_pct = _classify(spy_price, sma_200)
    return ({
        "regime": regime,
        "spy_price": spy_price,
        "sma_200": sma_200,
        "sma_50": sma_50,
        "distance_pct": distance_pct,
        "message": _build_message(regime, distance_pct, spy_price, sma_50, sma_200),
    }, source or "schwab")


def _mock_regime() -> dict:
    """Last-resort fallback so the dashboard and scanner never crash."""
    return {
        "regime": "BULL",
        "spy_price": 0.0,
        "sma_200": 0.0,
        "sma_50": 0.0,
        "distance_pct": 0.0,
        "message": "Market data unavailable — showing a placeholder regime. "
                   "Do not rely on this reading.",
        "data_source": "mock",
        "updated_at": datetime.utcnow().isoformat() + "Z",
    }


# ─────────────────────────────────────────────────────────── public API ───

def get_market_regime(db: Session, force: bool = False) -> dict:
    """
    Return today's market-regime payload, using the fallback ladder:
      today's cache row → fresh compute (then cache) → stale cache row
      (one warning per day) → mock.
    Payload keys: regime, spy_price, sma_200, sma_50, distance_pct,
    message, data_source, updated_at.
    """
    global _stale_warned_on
    today = _today_str()

    # 1) Today's cache
    row = db.query(MarketRegimeCache).filter(MarketRegimeCache.date == today).first()
    if row and not force:
        return row.to_dict()

    # 2) Fresh compute → upsert today's row
    fresh = _compute_fresh()
    if fresh:
        payload, source = fresh
        if row is None:
            row = MarketRegimeCache(date=today)
            db.add(row)
        row.regime = payload["regime"]
        row.spy_price = payload["spy_price"]
        row.sma_200 = payload["sma_200"]
        row.sma_50 = payload["sma_50"]
        row.distance_pct = payload["distance_pct"]
        row.message = payload["message"]
        row.data_source = source
        row.updated_at = datetime.utcnow()
        db.commit()
        return row.to_dict()

    # 3) Stale cache (most recent prior day)
    stale = (db.query(MarketRegimeCache)
             .order_by(MarketRegimeCache.date.desc())
             .first())
    if stale:
        if _stale_warned_on != today:
            print(f"[regime] WARNING: serving stale regime from {stale.date} "
                  f"(fresh SPY data unavailable)")
            _stale_warned_on = today
        out = stale.to_dict()
        out["data_source"] = "stale"
        return out

    # 4) Mock
    return _mock_regime()


def apply_regime_to_score(score: float, regime: str) -> tuple[float, str | None]:
    """
    Scanner hook. In a BEAR regime, cap every AI score at BEAR_SCORE_CAP; in a
    CAUTION regime, cap at CAUTION_SCORE_CAP. Returns (capped_score, note),
    note is a warning to append to the stock's reason/analysis, or None.
    Usage in the scan loop:
        score, regime_note = apply_regime_to_score(score, regime_payload["regime"])
    """
    if regime == "BEAR":
        capped = min(float(score), BEAR_SCORE_CAP)
        return capped, ("Market regime is BEAR (SPY below its 200-day average) — "
                        "score capped at 6/10; the environment is risky for new longs.")
    if regime == "CAUTION":
        capped = min(float(score), CAUTION_SCORE_CAP)
        return capped, ("Market regime is CAUTION (SPY near its 200-day "
                        "average) — trade smaller and be selective.")
    return float(score), None
