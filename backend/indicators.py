"""
Feature 1 — pure-Python technical indicators computed from real candle data.
No new dependencies. Every function returns None (or None components inside
a tuple/dict) when there isn't enough history to compute a meaningful value —
callers must treat None as "skip this", never guess a placeholder number.
"""


def rsi(closes: list[float], period: int = 14) -> float | None:
    """Wilder-smoothed RSI. Seeded with the SMA of the first `period` gains/losses."""
    if len(closes) < period + 1:
        return None

    diffs = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [d if d > 0 else 0.0 for d in diffs]
    losses = [-d if d < 0 else 0.0 for d in diffs]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(diffs)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100.0
    if avg_gain == 0:
        return 0.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def stochastic(
    highs: list[float], lows: list[float], closes: list[float],
    period: int = 14, smooth_d: int = 3,
) -> tuple[float, float] | None:
    """Returns (%K, %D). None if there isn't enough history or any window in
    the %D smoothing has a degenerate high==low range."""
    n = len(closes)
    if n < period + smooth_d - 1:
        return None

    k_values = []
    for offset in range(smooth_d):
        end = n - offset
        start = end - period
        if start < 0:
            return None
        hh = max(highs[start:end])
        ll = min(lows[start:end])
        if hh == ll:
            return None
        k = (closes[end - 1] - ll) / (hh - ll) * 100
        k_values.insert(0, k)

    k = round(k_values[-1], 2)
    d = round(sum(k_values) / len(k_values), 2)
    return k, d


def _wilder_smooth(values: list[float], period: int) -> list[float]:
    """Wilder's moving average: seed with the mean of the first `period`
    values, then smoothed[i] = smoothed[i-1]*(period-1)/period + values[i]/period.
    Used for TR/+DM/-DM (as ratios) and again for DX -> ADX — must be a true
    average in both cases, or the DX -> ADX step ends up `period`x too large."""
    if len(values) < period:
        return []
    seed = sum(values[:period]) / period
    smoothed = [seed]
    for v in values[period:]:
        smoothed.append(smoothed[-1] * (period - 1) / period + v / period)
    return smoothed


def adx(
    highs: list[float], lows: list[float], closes: list[float], period: int = 14,
) -> tuple[float, float, float] | None:
    """Returns (adx, plus_di, minus_di), Wilder-smoothed. Requires >= 2*period+1 bars."""
    n = len(closes)
    if n < 2 * period + 1:
        return None

    trs, plus_dms, minus_dms = [], [], []
    for i in range(1, n):
        up_move = highs[i] - highs[i - 1]
        down_move = lows[i - 1] - lows[i]
        plus_dms.append(up_move if (up_move > down_move and up_move > 0) else 0.0)
        minus_dms.append(down_move if (down_move > up_move and down_move > 0) else 0.0)
        trs.append(max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        ))

    smoothed_tr = _wilder_smooth(trs, period)
    smoothed_plus_dm = _wilder_smooth(plus_dms, period)
    smoothed_minus_dm = _wilder_smooth(minus_dms, period)
    if not smoothed_tr:
        return None

    plus_dis, minus_dis, dx_values = [], [], []
    for i in range(len(smoothed_tr)):
        atr = smoothed_tr[i]
        pdi = (smoothed_plus_dm[i] / atr * 100) if atr > 0 else 0.0
        mdi = (smoothed_minus_dm[i] / atr * 100) if atr > 0 else 0.0
        plus_dis.append(pdi)
        minus_dis.append(mdi)
        total = pdi + mdi
        dx_values.append(abs(pdi - mdi) / total * 100 if total > 0 else 0.0)

    smoothed_dx = _wilder_smooth(dx_values, period)
    if not smoothed_dx:
        return None

    return round(smoothed_dx[-1], 2), round(plus_dis[-1], 2), round(minus_dis[-1], 2)


def obv(closes: list[float], volumes: list[float]) -> dict | None:
    """Cumulative OBV series. obv_trend compares the last value to the value
    10 bars earlier: 'rising' / 'falling' / 'flat'. None if fewer than 11 bars."""
    if len(closes) < 11:
        return None

    series = [0.0]
    for i in range(1, len(closes)):
        if closes[i] > closes[i - 1]:
            series.append(series[-1] + volumes[i])
        elif closes[i] < closes[i - 1]:
            series.append(series[-1] - volumes[i])
        else:
            series.append(series[-1])

    current, prior = series[-1], series[-11]
    if current > prior:
        trend = "rising"
    elif current < prior:
        trend = "falling"
    else:
        trend = "flat"
    return {"value": int(current), "trend": trend}


def momentum_5d(closes: list[float]) -> float | None:
    """5-day momentum as a percent. Requires >= 6 bars."""
    if len(closes) < 6 or closes[-6] == 0:
        return None
    return round((closes[-1] / closes[-6] - 1) * 100, 2)


def support_distance(closes: list[float], period: int = 20) -> float | None:
    """% distance of the current close above its `period`-day low."""
    if len(closes) < period:
        return None
    low = min(closes[-period:])
    if low == 0:
        return None
    return round((closes[-1] - low) / low * 100, 2)


def compute_all_indicators(candles: list[dict]) -> dict:
    """candles: list of {open, high, low, close, volume} oldest -> newest.
    Returns a dict with rsi, adx, plus_di, minus_di, stoch_k, stoch_d,
    obv_trend, momentum_5d, support_distance — any of which may be None."""
    closes = [c["close"] for c in candles]
    highs = [c["high"] for c in candles]
    lows = [c["low"] for c in candles]
    volumes = [c["volume"] for c in candles]

    adx_result = adx(highs, lows, closes)
    stoch_result = stochastic(highs, lows, closes)
    obv_result = obv(closes, volumes)

    adx_val, plus_di, minus_di = adx_result if adx_result else (None, None, None)
    stoch_k, stoch_d = stoch_result if stoch_result else (None, None)

    return {
        "rsi": rsi(closes),
        "adx": adx_val,
        "plus_di": plus_di,
        "minus_di": minus_di,
        "stoch_k": stoch_k,
        "stoch_d": stoch_d,
        "obv_trend": obv_result["trend"] if obv_result else None,
        "momentum_5d": momentum_5d(closes),
        "support_distance": support_distance(closes),
    }
