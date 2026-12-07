"""
Mock data module — all public functions simulate Schwab API responses.
Real Schwab data is attempted first; mock is used as fallback.
"""

import math
import random
from datetime import datetime, timedelta, timezone
from schwab_client import get_quote, get_quotes, get_price_history as schwab_price_history

# ──────────────────────────────────────────────────────────────────────────────
# SWAP: Replace with Schwab API call here when ready — full stock universe
# ──────────────────────────────────────────────────────────────────────────────
STOCK_UNIVERSE = [
    # (ticker, company, sector, base_price, avg_vol_M, pe_ratio, mkt_cap_B, beta)
    ("AAPL", "Apple Inc.", "Technology", 185.0, 55.2, 28.5, 2850.0, 1.2),
    ("MSFT", "Microsoft Corp.", "Technology", 415.0, 22.1, 35.2, 3080.0, 0.9),
    ("GOOGL", "Alphabet Inc.", "Technology", 175.0, 24.8, 24.1, 2180.0, 1.1),
    ("AMZN", "Amazon.com Inc.", "Consumer Discretionary", 185.0, 44.6, 62.3, 1920.0, 1.3),
    ("NVDA", "NVIDIA Corp.", "Technology", 875.0, 41.2, 65.8, 2160.0, 1.7),
    ("META", "Meta Platforms Inc.", "Technology", 505.0, 18.9, 23.4, 1290.0, 1.2),
    ("TSLA", "Tesla Inc.", "Consumer Discretionary", 248.0, 108.5, 72.1, 790.0, 2.0),
    ("AMD", "Advanced Micro Devices", "Technology", 145.0, 62.3, 45.2, 235.0, 1.8),
    ("INTC", "Intel Corp.", "Technology", 35.0, 48.9, 15.2, 148.0, 0.8),
    ("CRM", "Salesforce Inc.", "Technology", 285.0, 5.8, 52.1, 275.0, 1.2),
    ("ADBE", "Adobe Inc.", "Technology", 585.0, 3.2, 42.8, 265.0, 1.1),
    ("ORCL", "Oracle Corp.", "Technology", 118.0, 8.9, 28.1, 321.0, 1.0),
    ("CSCO", "Cisco Systems Inc.", "Technology", 52.0, 19.8, 14.2, 212.0, 0.8),
    ("QCOM", "Qualcomm Inc.", "Technology", 155.0, 9.5, 18.2, 172.0, 1.3),
    ("TXN", "Texas Instruments", "Technology", 168.0, 5.1, 22.5, 153.0, 1.0),
    ("AVGO", "Broadcom Inc.", "Technology", 1245.0, 3.8, 25.1, 582.0, 1.2),
    ("MU", "Micron Technology", "Technology", 92.0, 20.5, 12.8, 102.0, 1.6),
    ("AMAT", "Applied Materials Inc.", "Technology", 185.0, 6.2, 18.9, 158.0, 1.4),
    ("KLAC", "KLA Corporation", "Technology", 665.0, 1.9, 22.1, 95.0, 1.3),
    ("NOW", "ServiceNow Inc.", "Technology", 778.0, 1.8, 68.2, 158.0, 1.2),
    ("JNJ", "Johnson & Johnson", "Healthcare", 152.0, 8.9, 16.8, 369.0, 0.5),
    ("PFE", "Pfizer Inc.", "Healthcare", 28.0, 32.5, 12.1, 158.0, 0.6),
    ("UNH", "UnitedHealth Group", "Healthcare", 525.0, 3.8, 22.1, 485.0, 0.6),
    ("ABBV", "AbbVie Inc.", "Healthcare", 168.0, 7.2, 19.8, 297.0, 0.7),
    ("MRK", "Merck & Co.", "Healthcare", 125.0, 9.1, 14.2, 318.0, 0.5),
    ("AMGN", "Amgen Inc.", "Healthcare", 285.0, 4.2, 15.8, 152.0, 0.6),
    ("GILD", "Gilead Sciences", "Healthcare", 82.0, 7.8, 14.1, 102.0, 0.7),
    ("JPM", "JPMorgan Chase & Co.", "Financials", 198.0, 11.2, 11.8, 572.0, 1.1),
    ("BAC", "Bank of America Corp.", "Financials", 38.0, 48.9, 10.2, 298.0, 1.3),
    ("WFC", "Wells Fargo & Co.", "Financials", 55.0, 22.1, 10.8, 205.0, 1.2),
    ("GS", "Goldman Sachs Group", "Financials", 488.0, 3.2, 12.1, 158.0, 1.4),
    ("V", "Visa Inc.", "Financials", 275.0, 8.9, 31.2, 562.0, 0.9),
    ("MA", "Mastercard Inc.", "Financials", 455.0, 3.8, 34.8, 428.0, 1.0),
    ("WMT", "Walmart Inc.", "Consumer Staples", 185.0, 8.2, 28.1, 498.0, 0.5),
    ("TGT", "Target Corp.", "Consumer Staples", 152.0, 5.9, 16.8, 71.0, 0.8),
    ("COST", "Costco Wholesale Corp.", "Consumer Staples", 745.0, 2.8, 45.2, 331.0, 0.7),
    ("HD", "The Home Depot Inc.", "Consumer Discretionary", 365.0, 4.2, 22.1, 361.0, 1.0),
    ("NKE", "Nike Inc.", "Consumer Discretionary", 102.0, 9.8, 28.5, 153.0, 0.9),
    ("MCD", "McDonald's Corp.", "Consumer Discretionary", 295.0, 4.1, 23.8, 215.0, 0.7),
    ("SBUX", "Starbucks Corp.", "Consumer Discretionary", 92.0, 8.9, 24.1, 102.0, 0.9),
    ("KO", "The Coca-Cola Co.", "Consumer Staples", 62.0, 16.8, 24.5, 268.0, 0.4),
    ("PEP", "PepsiCo Inc.", "Consumer Staples", 172.0, 6.8, 22.8, 236.0, 0.5),
    ("PG", "Procter & Gamble Co.", "Consumer Staples", 158.0, 7.2, 25.1, 372.0, 0.4),
    ("XOM", "Exxon Mobil Corp.", "Energy", 108.0, 22.5, 12.1, 458.0, 0.9),
    ("CVX", "Chevron Corp.", "Energy", 155.0, 11.8, 12.8, 296.0, 0.8),
    ("COP", "ConocoPhillips", "Energy", 115.0, 8.9, 14.2, 145.0, 0.9),
    ("SLB", "Schlumberger Ltd.", "Energy", 45.0, 12.5, 16.8, 64.0, 1.1),
    ("BA", "Boeing Co.", "Industrials", 225.0, 8.9, -18.5, 135.0, 1.4),
    ("CAT", "Caterpillar Inc.", "Industrials", 335.0, 3.8, 15.2, 162.0, 0.9),
    ("LMT", "Lockheed Martin Corp.", "Industrials", 475.0, 1.8, 16.8, 122.0, 0.5),
]

# SWAP: Replace with Schwab API call here when ready — mock news headlines
SECTOR_NEWS = {
    "Technology": [
        ("Tech sector sees record AI chip demand as hyperscalers accelerate buildout", 0.8),
        ("Semiconductor equipment orders surge 34% YoY amid capacity expansion race", 0.7),
        ("Software enterprise deals slow as CFOs tighten cloud spending budgets", -0.5),
        ("Cybersecurity spending remains robust despite broader IT budget freezes", 0.4),
        ("Big Tech earnings beat consensus on cloud and advertising revenue strength", 0.8),
        ("FTC launches antitrust review of major cloud platform bundling practices", -0.6),
        ("Open-source AI models threaten premium pricing power of large vendors", -0.4),
        ("Nvidia data center revenue grows 122% as AI training workloads explode", 0.9),
    ],
    "Healthcare": [
        ("FDA approves breakthrough therapy designation for novel oncology compound", 0.8),
        ("CMS proposes 3.2% Medicare Advantage rate reduction for next fiscal year", -0.6),
        ("GLP-1 weight loss drugs expand addressable market to cardiovascular indications", 0.7),
        ("Drug pricing reform bill advances in Senate, pressuring pharma margins", -0.5),
        ("Biotech M&A heats up as big pharma seeks pipeline replenishment post-patent cliff", 0.6),
        ("Hospital systems report capacity constraints driving strong device demand", 0.5),
        ("NIH funding cuts create uncertainty for early-stage clinical trial pipelines", -0.4),
    ],
    "Financials": [
        ("Fed signals higher-for-longer rate stance, boosting net interest margin outlook", 0.7),
        ("Credit card delinquencies tick up 40bps QoQ, raising consumer stress concerns", -0.5),
        ("Investment banking pipeline rebounds as M&A activity accelerates into year-end", 0.7),
        ("Regional banks face commercial real estate repricing headwinds in H2", -0.6),
        ("Payment networks report cross-border transaction growth of 18% YoY", 0.7),
        ("Basel III endgame capital rules finalized, slightly better than feared", 0.3),
    ],
    "Consumer Discretionary": [
        ("Retail sales beat estimates as consumer spending proves resilient", 0.6),
        ("E-commerce penetration continues to pressure brick-and-mortar margins", -0.4),
        ("Restaurant chains report same-store sales growth supported by menu price hikes", 0.5),
        ("Consumer sentiment index falls for third straight month on inflation concerns", -0.5),
        ("Athletic wear category outperforms as health and wellness spending remains elevated", 0.6),
    ],
    "Consumer Staples": [
        ("Grocery chains report volume recovery as private label share stabilizes", 0.4),
        ("Commodity cost tailwinds expected to support gross margin expansion in Q3", 0.6),
        ("Private label substitution slows as branded goods justify premium pricing", 0.4),
        ("Emerging market volume growth accelerates, offsetting developed market softness", 0.5),
    ],
    "Energy": [
        ("OPEC+ extends voluntary output cuts through Q1, supporting crude floor", 0.6),
        ("Natural gas prices rally on unexpected LNG export demand surge", 0.5),
        ("E&P companies increase capital return programs as FCF generation improves", 0.6),
        ("Energy transition headwinds mount as EV adoption accelerates globally", -0.4),
    ],
    "Industrials": [
        ("Defense budget increases across NATO members drive multi-year backlog growth", 0.7),
        ("Aerospace delivery schedules slip further as supply chain normalization lags", -0.5),
        ("Infrastructure spending bill accelerates heavy equipment demand cycle", 0.6),
        ("Manufacturing PMI expands for second consecutive month, signaling recovery", 0.5),
    ],
}

# Interval → number of trading days to generate
INTERVAL_DAYS: dict[str, int] = {
    "Today": 1,
    "5D": 5,
    "1M": 22,
    "3M": 65,
    "6M": 130,
    "1Y": 252,
    "2Y": 504,
    "5Y": 1260,
    "Max": 1820,
}

# Recommended default aggregation per interval
DEFAULT_AGGREGATION: dict[str, str] = {
    "Today": "5min",
    "5D": "15min",
    "1M": "1H",
    "3M": "4H",
    "6M": "1D",
    "1Y": "1W",
    "2Y": "1W",
    "5Y": "1W",
    "Max": "1W",
}

INTRADAY_MINUTES: dict[str, int] = {
    "1min": 1, "2min": 2, "5min": 5,
    "10min": 10, "15min": 15, "30min": 30,
}
HOURLY_HOURS: dict[str, int] = {"1H": 1, "2H": 2, "4H": 4}
MULTIDAY_DAYS: dict[str, int] = {"1D": 1, "2D": 2, "3D": 3, "1W": 5, "1M": 22}


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────

def _rng(ticker: str) -> random.Random:
    seed = sum(ord(c) * (i + 1) for i, c in enumerate(ticker))
    return random.Random(seed)


def _get_stock_info(ticker: str) -> dict:
    # SWAP: Replace with Schwab API call here when ready
    for s in STOCK_UNIVERSE:
        if s[0] == ticker:
            return {"ticker": s[0], "company": s[1], "sector": s[2],
                    "base_price": s[3], "avg_vol_m": s[4], "pe_ratio": s[5],
                    "mkt_cap_b": s[6], "beta": s[7]}
    seed_val = sum(ord(c) for c in ticker)
    return {"ticker": ticker, "company": f"{ticker} Corp.", "sector": "Technology",
            "base_price": 50.0 + (seed_val % 200), "avg_vol_m": 5.0,
            "pe_ratio": 20.0, "mkt_cap_b": 10.0, "beta": 1.0}


def _to_unix(dt: datetime) -> int:
    return int(dt.replace(tzinfo=timezone.utc).timestamp())


# ──────────────────────────────────────────────────────────────────────────────
# OHLCV Data Generation
# ──────────────────────────────────────────────────────────────────────────────

def _generate_daily_candles(ticker: str, trading_days: int) -> list[dict]:
    """Generate daily OHLCV candles going back `trading_days` from today."""
    info = _get_stock_info(ticker)
    rng = _rng(ticker)
    base = info["base_price"]
    beta = info["beta"]
    avg_vol = info["avg_vol_m"] * 1_000_000

    seed_val = sum(ord(c) for c in ticker)
    trend_bias = 0.0008 if seed_val % 3 == 0 else (-0.0006 if seed_val % 3 == 1 else 0.0002)

    # Walk backward from today to find enough trading days
    candles = []
    price = base * rng.uniform(0.70, 0.85)  # start lower so it can trend
    current_date = datetime.utcnow() - timedelta(days=int(trading_days * 1.45))

    while len(candles) < trading_days:
        current_date += timedelta(days=1)
        if current_date.weekday() >= 5:
            continue

        daily_vol = beta * 0.012
        change = rng.gauss(trend_bias, daily_vol)
        open_p = price
        close_p = round(price * (1 + change), 2)
        wick_up = abs(rng.gauss(0, daily_vol * 0.4))
        wick_dn = abs(rng.gauss(0, daily_vol * 0.4))
        high_p = round(max(open_p, close_p) * (1 + wick_up), 2)
        low_p = round(min(open_p, close_p) * (1 - wick_dn), 2)
        vol_spike = rng.uniform(0.5, 2.8) if rng.random() < 0.12 else rng.uniform(0.7, 1.3)
        volume = max(100_000, int(avg_vol * vol_spike))

        candles.append({
            "time": current_date.strftime("%Y-%m-%d"),
            "open": open_p, "high": high_p, "low": low_p,
            "close": close_p, "volume": volume,
        })
        price = close_p

    return candles


def _generate_intraday_candles(ticker: str, trading_days: int, minutes_per_candle: int) -> list[dict]:
    """Generate intraday OHLCV candles with Unix timestamps."""
    # SWAP: Replace with Schwab API call here when ready
    info = _get_stock_info(ticker)
    rng = _rng(ticker + f"intra{minutes_per_candle}")
    beta = info["beta"]
    avg_vol_per_min = info["avg_vol_m"] * 1_000_000 / 390

    session_minutes = 390  # 9:30–4:00 PM = 390 minutes
    candles_per_day = session_minutes // minutes_per_candle

    # Get the most recent daily close to anchor intraday price
    daily = _generate_daily_candles(ticker, max(5, trading_days + 2))
    price = daily[-trading_days - 1]["close"] if len(daily) > trading_days else daily[0]["close"]

    result = []
    # Generate for the last `trading_days` trading sessions
    cal_days = trading_days + int(trading_days * 0.45) + 5
    current_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    current_date -= timedelta(days=cal_days)

    sessions_done = 0
    while sessions_done < trading_days:
        current_date += timedelta(days=1)
        if current_date.weekday() >= 5:
            continue

        # Overnight gap
        overnight = rng.gauss(0.0001, 0.004 * beta)
        price = price * (1 + overnight)

        session_start = current_date.replace(hour=14, minute=30)  # 9:30 ET = 14:30 UTC

        for i in range(candles_per_day):
            t = session_start + timedelta(minutes=i * minutes_per_candle)
            progress = i / candles_per_day
            # U-shaped volume: high at open/close, low midday
            vol_mult = 2.0 - abs(progress - 0.5) * 2.5
            vol_mult = max(0.4, min(3.5, vol_mult))

            intraday_sigma = beta * 0.0015 * math.sqrt(minutes_per_candle)
            change = rng.gauss(0.00005, intraday_sigma)
            open_p = price
            close_p = round(open_p * (1 + change), 2)
            wick = beta * 0.0005 * math.sqrt(minutes_per_candle)
            high_p = round(max(open_p, close_p) * (1 + abs(rng.gauss(0, wick))), 2)
            low_p = round(min(open_p, close_p) * (1 - abs(rng.gauss(0, wick))), 2)
            volume = max(1000, int(avg_vol_per_min * minutes_per_candle * vol_mult))

            result.append({
                "time": _to_unix(t),
                "open": open_p, "high": high_p, "low": low_p,
                "close": close_p, "volume": volume,
            })
            price = close_p

        sessions_done += 1

    return result


def _generate_hourly_candles(ticker: str, trading_days: int, hours_per_candle: int) -> list[dict]:
    """Generate hourly OHLCV candles with Unix timestamps."""
    # SWAP: Replace with Schwab API call here when ready
    # Resample from minute data for accuracy
    minute_data = _generate_intraday_candles(ticker, trading_days, 60)

    if hours_per_candle == 1:
        return minute_data

    # Group into N-hour buckets
    result = []
    bucket: list[dict] = []
    bucket_count = 0

    for candle in minute_data:
        bucket.append(candle)
        if len(bucket) == hours_per_candle:
            result.append({
                "time": bucket[0]["time"],
                "open": bucket[0]["open"],
                "high": max(c["high"] for c in bucket),
                "low": min(c["low"] for c in bucket),
                "close": bucket[-1]["close"],
                "volume": sum(c["volume"] for c in bucket),
            })
            bucket = []

    if bucket:
        result.append({
            "time": bucket[0]["time"],
            "open": bucket[0]["open"],
            "high": max(c["high"] for c in bucket),
            "low": min(c["low"] for c in bucket),
            "close": bucket[-1]["close"],
            "volume": sum(c["volume"] for c in bucket),
        })

    return result


def _resample_candles(daily_candles: list[dict], period_days: int) -> list[dict]:
    """Aggregate daily candles into N-day, weekly, or monthly candles."""
    if period_days <= 1:
        return daily_candles

    result = []
    bucket: list[dict] = []

    for candle in daily_candles:
        bucket.append(candle)
        if len(bucket) == period_days:
            result.append({
                "time": bucket[0]["time"],
                "open": bucket[0]["open"],
                "high": max(c["high"] for c in bucket),
                "low": min(c["low"] for c in bucket),
                "close": bucket[-1]["close"],
                "volume": sum(c["volume"] for c in bucket),
            })
            bucket = []

    if bucket:
        result.append({
            "time": bucket[0]["time"],
            "open": bucket[0]["open"],
            "high": max(c["high"] for c in bucket),
            "low": min(c["low"] for c in bucket),
            "close": bucket[-1]["close"],
            "volume": sum(c["volume"] for c in bucket),
        })

    return result


def get_ohlcv_data(
    ticker: str,
    interval: str = "1Y",
    aggregation: str = "1D",
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Return OHLCV candle data and metadata for the chart."""
    # Try Schwab first (only when no custom date range — Schwab uses period, not date range)
    if not from_date and not to_date:
        schwab = schwab_price_history(ticker, interval, aggregation)
        if schwab:
            schwab["aggregation"] = aggregation
            return schwab

    # Custom date range overrides the interval
    if from_date and to_date:
        try:
            fd = datetime.fromisoformat(from_date)
            td = datetime.fromisoformat(to_date)
            trading_days = max(1, int((td - fd).days * 5 / 7))
        except ValueError:
            trading_days = INTERVAL_DAYS.get(interval, 252)
    else:
        trading_days = INTERVAL_DAYS.get(interval, 252)

    is_intraday = aggregation in INTRADAY_MINUTES
    is_hourly = aggregation in HOURLY_HOURS
    time_format = "timestamp" if (is_intraday or is_hourly) else "date"

    if is_intraday:
        candles = _generate_intraday_candles(ticker, trading_days, INTRADAY_MINUTES[aggregation])
    elif is_hourly:
        candles = _generate_hourly_candles(ticker, trading_days, HOURLY_HOURS[aggregation])
    else:
        period_days = MULTIDAY_DAYS.get(aggregation, 1)
        daily = _generate_daily_candles(ticker, trading_days)
        candles = _resample_candles(daily, period_days) if period_days > 1 else daily

    return {"candles": candles, "time_format": time_format, "aggregation": aggregation}


def get_overview_data(ticker: str) -> dict:
    """Full daily history (Max timeframe) for the navigator overview bar."""
    schwab = schwab_price_history(ticker, "Max", "1W")
    if schwab:
        return schwab
    candles = _generate_daily_candles(ticker, INTERVAL_DAYS["Max"])
    return {"candles": candles, "time_format": "date"}


# ──────────────────────────────────────────────────────────────────────────────
# Technical Indicator Calculations
# ──────────────────────────────────────────────────────────────────────────────

def _calc_rsi(closes: list[float], period: int = 14) -> float:
    if len(closes) < period + 1:
        return 50.0
    gains, losses = [], []
    for i in range(1, period + 1):
        diff = closes[-i] - closes[-i - 1]
        (gains if diff >= 0 else losses).append(abs(diff))
    avg_gain = sum(gains) / period if gains else 0.0
    avg_loss = sum(losses) / period if losses else 0.0
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def _calc_sma(closes: list[float], period: int) -> float:
    if len(closes) < period:
        return closes[-1] if closes else 0.0
    return round(sum(closes[-period:]) / period, 2)


def _calc_macd(closes: list[float]):
    def ema_series(data, n):
        k = 2 / (n + 1)
        result = [data[0]]
        for v in data[1:]:
            result.append(v * k + result[-1] * (1 - k))
        return result

    if len(closes) < 35:
        return 0.0, 0.0, 0.0
    ema12_s = ema_series(closes, 12)
    ema26_s = ema_series(closes, 26)
    macd_s = [round(e12 - e26, 4) for e12, e26 in zip(ema12_s, ema26_s)]
    if len(macd_s) < 9:
        return macd_s[-1], macd_s[-1], 0.0
    sig_s = ema_series(macd_s, 9)
    macd_line = round(macd_s[-1], 4)
    signal = round(sig_s[-1], 4)
    return macd_line, signal, round(macd_line - signal, 4)


def _calc_bollinger_bands(closes: list[float], period: int = 20, std_devs: float = 2.0) -> dict:
    if len(closes) < period:
        p = closes[-1] if closes else 0.0
        return {"upper": p, "middle": p, "lower": p, "pct_b": 0.5, "bandwidth": 0.0}
    window = closes[-period:]
    middle = sum(window) / period
    variance = sum((c - middle) ** 2 for c in window) / period
    std = math.sqrt(variance)
    upper = round(middle + std_devs * std, 2)
    lower = round(middle - std_devs * std, 2)
    middle = round(middle, 2)
    price = closes[-1]
    pct_b = round((price - lower) / (upper - lower), 4) if upper != lower else 0.5
    bandwidth = round((upper - lower) / middle * 100, 2) if middle else 0.0
    return {"upper": upper, "middle": middle, "lower": lower,
            "pct_b": pct_b, "bandwidth": bandwidth}


def _calc_atr(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> float:
    if len(closes) < 2:
        return 0.0
    trs = []
    for i in range(1, min(len(closes), period + 5)):
        tr = max(
            highs[-i] - lows[-i],
            abs(highs[-i] - closes[-i - 1]),
            abs(lows[-i] - closes[-i - 1]),
        )
        trs.append(tr)
    if not trs:
        return 0.0
    return round(sum(trs[:period]) / min(len(trs), period), 4)


def _calc_adx(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> dict:
    if len(closes) < period * 2:
        return {"adx": 20.0, "plus_di": 20.0, "minus_di": 20.0, "trend_strength": "Weak"}

    def wilder_smooth(data: list[float], n: int) -> list[float]:
        if not data:
            return []
        result = [sum(data[:n]) / n] if len(data) >= n else [sum(data) / len(data)]
        for i in range(n, len(data)):
            result.append(result[-1] * (n - 1) / n + data[i] / n)
        return result

    trs, plus_dms, minus_dms = [], [], []
    for i in range(1, len(closes)):
        h_diff = highs[i] - highs[i - 1]
        l_diff = lows[i - 1] - lows[i]
        plus_dms.append(h_diff if h_diff > l_diff and h_diff > 0 else 0.0)
        minus_dms.append(l_diff if l_diff > h_diff and l_diff > 0 else 0.0)
        trs.append(max(highs[i] - lows[i],
                       abs(highs[i] - closes[i - 1]),
                       abs(lows[i] - closes[i - 1])))

    s_tr = wilder_smooth(trs, period)
    s_plus = wilder_smooth(plus_dms, period)
    s_minus = wilder_smooth(minus_dms, period)

    plus_dis, minus_dis, dx_vals = [], [], []
    for i in range(len(s_tr)):
        atr = s_tr[i]
        pdi = (s_plus[i] / atr * 100) if atr > 0 else 0.0
        mdi = (s_minus[i] / atr * 100) if atr > 0 else 0.0
        plus_dis.append(pdi)
        minus_dis.append(mdi)
        total = pdi + mdi
        dx_vals.append(abs(pdi - mdi) / total * 100 if total > 0 else 0.0)

    adx_smooth = wilder_smooth(dx_vals, period)
    adx = round(adx_smooth[-1], 1) if adx_smooth else 20.0
    plus_di = round(plus_dis[-1], 1) if plus_dis else 20.0
    minus_di = round(minus_dis[-1], 1) if minus_dis else 20.0
    trend_strength = "Strong" if adx >= 40 else ("Developing" if adx >= 25 else "Weak")

    return {"adx": adx, "plus_di": plus_di, "minus_di": minus_di,
            "trend_strength": trend_strength}


def _calc_stochastic(
    highs: list[float], lows: list[float], closes: list[float],
    k_period: int = 14, d_period: int = 3,
) -> dict:
    if len(closes) < k_period + d_period:
        return {"k": 50.0, "d": 50.0, "signal": "Neutral"}

    k_values = []
    for offset in range(d_period + 1):
        end = len(closes) - offset
        start = max(0, end - k_period)
        hh = max(highs[start:end]) if highs[start:end] else closes[end - 1]
        ll = min(lows[start:end]) if lows[start:end] else closes[end - 1]
        c = closes[end - 1]
        k = (c - ll) / (hh - ll) * 100 if hh != ll else 50.0
        k_values.insert(0, k)

    k = round(k_values[-1], 1)
    d = round(sum(k_values[-d_period:]) / d_period, 1) if len(k_values) >= d_period else k
    signal = "Overbought" if k > 80 else ("Oversold" if k < 20 else "Neutral")
    return {"k": k, "d": d, "signal": signal}


def _calc_obv(closes: list[float], volumes: list[float]) -> dict:
    if len(closes) < 2:
        return {"trend": "Neutral", "value": 0}
    obv = 0
    history = [0]
    for i in range(1, len(closes)):
        if closes[i] > closes[i - 1]:
            obv += volumes[i]
        elif closes[i] < closes[i - 1]:
            obv -= volumes[i]
        history.append(obv)
    lookback = min(20, len(history))
    trend = "Accumulation" if history[-1] > history[-lookback] else "Distribution"
    return {"trend": trend, "value": int(obv)}


def _detect_patterns(candles: list[dict]) -> list[dict]:
    """Detect candlestick patterns in the last 3 candles."""
    if len(candles) < 3:
        return []

    def body(c):
        return abs(c["close"] - c["open"])

    def rng(c):
        return c["high"] - c["low"]

    def is_bull(c):
        return c["close"] > c["open"]

    def is_bear(c):
        return c["close"] < c["open"]

    c1, c2, c3 = candles[-3], candles[-2], candles[-1]
    patterns = []

    # Doji
    if rng(c3) > 0 and body(c3) / rng(c3) < 0.08:
        patterns.append({"pattern": "Doji", "type": "neutral",
                         "description": "Indecision candle — neither bulls nor bears in control"})

    # Hammer (bullish reversal at lows)
    lower_wick = min(c3["open"], c3["close"]) - c3["low"]
    upper_wick = c3["high"] - max(c3["open"], c3["close"])
    if rng(c3) > 0 and body(c3) > 0 and lower_wick >= 2 * body(c3) and upper_wick <= 0.15 * rng(c3):
        patterns.append({"pattern": "Hammer", "type": "bullish",
                         "description": "Long lower wick shows strong rejection of lower prices"})

    # Shooting Star (bearish reversal at highs)
    upper_wick2 = c3["high"] - max(c3["open"], c3["close"])
    lower_wick2 = min(c3["open"], c3["close"]) - c3["low"]
    if rng(c3) > 0 and body(c3) > 0 and upper_wick2 >= 2 * body(c3) and lower_wick2 <= 0.15 * rng(c3):
        patterns.append({"pattern": "Shooting Star", "type": "bearish",
                         "description": "Long upper wick shows strong rejection of higher prices"})

    # Bullish Engulfing
    if is_bear(c2) and is_bull(c3):
        if c3["open"] <= c2["close"] and c3["close"] >= c2["open"]:
            patterns.append({"pattern": "Bullish Engulfing", "type": "bullish",
                             "description": "Buyers fully overwhelmed sellers — strong reversal signal"})

    # Bearish Engulfing
    if is_bull(c2) and is_bear(c3):
        if c3["open"] >= c2["close"] and c3["close"] <= c2["open"]:
            patterns.append({"pattern": "Bearish Engulfing", "type": "bearish",
                             "description": "Sellers fully overwhelmed buyers — strong reversal signal"})

    # Morning Star (3-candle bullish reversal)
    if (is_bear(c1) and body(c2) < 0.3 * body(c1) and is_bull(c3)
            and c3["close"] > (c1["open"] + c1["close"]) / 2):
        patterns.append({"pattern": "Morning Star", "type": "bullish",
                         "description": "Three-candle bullish reversal at the bottom of a downtrend"})

    # Evening Star (3-candle bearish reversal)
    if (is_bull(c1) and body(c2) < 0.3 * body(c1) and is_bear(c3)
            and c3["close"] < (c1["open"] + c1["close"]) / 2):
        patterns.append({"pattern": "Evening Star", "type": "bearish",
                         "description": "Three-candle bearish reversal at the top of an uptrend"})

    return patterns


# ──────────────────────────────────────────────────────────────────────────────
# Full Technical Package
# ──────────────────────────────────────────────────────────────────────────────

def get_technicals(ticker: str) -> dict:
    """
    Calculate all technical indicators from daily data.
    Always uses daily data regardless of the chart aggregation setting.
    SWAP: Replace with Schwab API call here when ready
    """
    daily = _generate_daily_candles(ticker, 60)
    closes = [c["close"] for c in daily]
    highs = [c["high"] for c in daily]
    lows = [c["low"] for c in daily]
    volumes = [c["volume"] for c in daily]

    rsi = _calc_rsi(closes)
    ma20 = _calc_sma(closes, 20)
    ma50 = _calc_sma(closes, 50)
    ma200 = _calc_sma(closes, 200)
    macd_line, macd_signal, macd_hist = _calc_macd(closes)
    bb = _calc_bollinger_bands(closes)
    atr = _calc_atr(highs, lows, closes)
    adx = _calc_adx(highs, lows, closes)
    stoch = _calc_stochastic(highs, lows, closes)
    obv = _calc_obv(closes, volumes)
    patterns = _detect_patterns(daily[-10:])

    current_price = closes[-1]
    prev_close = closes[-2] if len(closes) >= 2 else current_price
    change_pct = round((current_price - prev_close) / prev_close * 100, 2)
    momentum_5d = round((current_price - closes[-6]) / closes[-6] * 100, 2) if len(closes) >= 6 else 0.0
    avg_vol = sum(volumes[-30:]) / min(30, len(volumes))
    vol_ratio = round(volumes[-1] / avg_vol, 2)
    low_20d = min(closes[-20:]) if len(closes) >= 20 else current_price
    support_distance = round((current_price - low_20d) / low_20d * 100, 2)

    return {
        "current_price": round(current_price, 2),
        "prev_close": round(prev_close, 2),
        "change_pct": change_pct,
        # Core
        "rsi": rsi,
        "macd_line": macd_line,
        "macd_signal": macd_signal,
        "macd_histogram": macd_hist,
        "ma20": ma20,
        "ma50": ma50,
        "ma200": ma200,
        "volume": volumes[-1],
        "avg_volume": int(avg_vol),
        "volume_ratio": vol_ratio,
        "momentum_5d": momentum_5d,
        "support_distance": support_distance,
        # New
        "bb_upper": bb["upper"],
        "bb_middle": bb["middle"],
        "bb_lower": bb["lower"],
        "bb_pct_b": bb["pct_b"],
        "bb_bandwidth": bb["bandwidth"],
        "atr": atr,
        "adx": adx["adx"],
        "adx_plus_di": adx["plus_di"],
        "adx_minus_di": adx["minus_di"],
        "adx_trend_strength": adx["trend_strength"],
        "stoch_k": stoch["k"],
        "stoch_d": stoch["d"],
        "stoch_signal": stoch["signal"],
        "obv_trend": obv["trend"],
        "obv_value": obv["value"],
        "patterns": patterns,
    }


def get_stock_score(ticker: str) -> dict:
    """Score stock 1–10 for swing trading opportunity (deterministic, no AI)."""
    # SWAP: Replace with Schwab API call here when ready
    t = get_technicals(ticker)
    rsi = t["rsi"]
    vol_ratio = t["volume_ratio"]
    momentum = t["momentum_5d"]
    support_dist = t["support_distance"]

    score = 5.0
    if 40 <= rsi <= 60:
        score += 1.5
    elif 30 <= rsi < 40 or 60 < rsi <= 70:
        score += 0.5
    elif rsi < 30:
        score += 2.0
    elif rsi > 70:
        score -= 1.5

    if vol_ratio >= 2.0:
        score += 2.0
    elif vol_ratio >= 1.5:
        score += 1.0
    elif vol_ratio < 0.7:
        score -= 1.0

    if 1.5 <= momentum <= 6:
        score += 1.5
    elif momentum > 6:
        score += 0.5
    elif -1.5 <= momentum < 0:
        score -= 0.5
    elif momentum < -3:
        score -= 1.5

    if support_dist <= 2:
        score += 1.0
    elif support_dist <= 5:
        score += 0.5

    # Bonus: ADX trend confirmation
    if t["adx"] >= 25 and t["adx_plus_di"] > t["adx_minus_di"]:
        score += 0.5

    # Stochastic bonus
    if t["stoch_k"] < 25:
        score += 0.5
    elif t["stoch_k"] > 80:
        score -= 0.5

    score = max(1.0, min(10.0, round(score, 1)))
    if score >= 8:
        signal = "Breakout" if momentum > 4 else ("Oversold" if rsi < 35 else "Momentum")
    elif score >= 6:
        signal = "Watch"
    else:
        signal = "Avoid"

    return {"score": score, "signal": signal, "technicals": t}


# ──────────────────────────────────────────────────────────────────────────────
# News, Market Overview, AI Fallbacks — unchanged from original
# ──────────────────────────────────────────────────────────────────────────────

def get_news(ticker: str) -> list[dict]:
    # SWAP: Replace with Schwab API call here when ready
    info = _get_stock_info(ticker)
    sector = info["sector"]
    rng = _rng(ticker + "news")
    pool = SECTOR_NEWS.get(sector, SECTOR_NEWS["Technology"])
    chosen = rng.sample(pool, min(5, len(pool)))
    headlines = []
    for i, (headline, score) in enumerate(chosen):
        days_ago = i * rng.randint(1, 3)
        pub_date = (datetime.utcnow() - timedelta(days=days_ago)).strftime("%b %d, %Y")
        sentiment = "bullish" if score > 0.2 else ("bearish" if score < -0.2 else "neutral")
        headlines.append({
            "headline": headline,
            "source": rng.choice(["Bloomberg", "Reuters", "WSJ", "CNBC", "Barron's", "MarketWatch"]),
            "published": pub_date,
            "sentiment": sentiment,
            "sentiment_score": score,
            "insight": "",
        })
    return headlines


_last_scan_used_mock = False


def used_mock_data() -> bool:
    """Whether the most recent get_all_stocks_summary() call fell back to mock data."""
    return _last_scan_used_mock


def get_all_stocks_summary() -> list[dict]:
    global _last_scan_used_mock
    # Try Schwab for real price/change/volume — fall back to mock per-ticker if unavailable
    tickers = [s[0] for s in STOCK_UNIVERSE]
    schwab_quotes = get_quotes(tickers)  # dict keyed by ticker, or None
    _last_scan_used_mock = not bool(schwab_quotes)
    if _last_scan_used_mock:
        print("Falling back to mock data")

    results = []
    for s in STOCK_UNIVERSE:
        ticker = s[0]
        info = _get_stock_info(ticker)
        score_data = get_stock_score(ticker)
        t = score_data["technicals"]
        rng_inst = _rng(ticker + "gap")
        fallback_gap_pct = round(t["change_pct"] * 0.4 + rng_inst.uniform(-0.3, 0.3), 2)
        relative_strength_5d = round(t["momentum_5d"] - t["momentum_5d"] * 0.6, 2)

        if schwab_quotes and ticker in schwab_quotes:
            sq = schwab_quotes[ticker]
            price = round(sq["price"] or t["current_price"], 2)
            change_pct = sq["change_pct"]
            volume = sq["volume"] or t["volume"]
            avg_volume = t["avg_volume"]
            volume_ratio = round(volume / avg_volume, 2) if avg_volume > 0 else t["volume_ratio"]
            if sq.get("open") and sq.get("prev_close"):
                gap_pct = round((sq["open"] - sq["prev_close"]) / sq["prev_close"] * 100, 2)
            else:
                gap_pct = fallback_gap_pct
        else:
            price = t["current_price"]
            change_pct = t["change_pct"]
            volume = t["volume"]
            avg_volume = t["avg_volume"]
            volume_ratio = t["volume_ratio"]
            gap_pct = fallback_gap_pct

        results.append({
            "ticker": ticker, "company": info["company"], "sector": info["sector"],
            "price": price, "change_pct": change_pct,
            "volume": volume, "avg_volume": avg_volume,
            "volume_ratio": volume_ratio,
            "score": score_data["score"], "signal": score_data["signal"],
            "rsi": t["rsi"], "momentum_5d": t["momentum_5d"],
            "gap_pct": gap_pct,
            "relative_strength_5d": relative_strength_5d,
        })
    return results


def get_market_overview() -> dict:
    # Try Schwab first using ETF proxies (SPY=S&P500, QQQ=NASDAQ, DIA=DOW, $VIX.X=VIX)
    schwab_quotes = get_quotes(["SPY", "QQQ", "DIA", "$VIX.X"])
    if schwab_quotes:
        spy = schwab_quotes.get("SPY")
        qqq = schwab_quotes.get("QQQ")
        dia = schwab_quotes.get("DIA")
        vix = schwab_quotes.get("$VIX.X")
        if spy and qqq and dia:
            return {
                "sp500": {"name": "S&P 500", "price": spy["price"], "change_pct": spy["change_pct"]},
                "nasdaq": {"name": "NASDAQ", "price": qqq["price"], "change_pct": qqq["change_pct"]},
                "dow": {"name": "DOW", "price": dia["price"], "change_pct": dia["change_pct"]},
                "vix": {
                    "name": "VIX",
                    "price": vix["price"] if vix else 0.0,
                    "change_pct": vix["change_pct"] if vix else 0.0,
                },
            }

    # Fall back to mock
    today = datetime.utcnow()
    rng = random.Random(today.day + today.month * 31)

    def idx(base, vol=0.008):
        chg = round(rng.gauss(0.001, vol) * 100, 2)
        return {"price": round(base * (1 + chg / 100), 2), "change_pct": chg}

    return {
        "sp500": {"name": "S&P 500", **idx(5280)},
        "nasdaq": {"name": "NASDAQ", **idx(18650, 0.012)},
        "dow": {"name": "DOW", **idx(39250, 0.007)},
        "vix": {"name": "VIX", "price": round(rng.uniform(13, 22), 2),
                "change_pct": round(rng.gauss(0, 5), 2)},
    }


def get_mock_ai_analysis(
    ticker: str, technicals: dict, score: float,
    account_size: float = 100_000.0, risk_pct: float = 1.0,
) -> dict:
    """Plausible mock AI analysis used when no Gemini API key is configured."""
    info = _get_stock_info(ticker)
    price = technicals["current_price"]
    dollar_risk = account_size * risk_pct / 100

    if score >= 7.5:
        verdict, confidence, stop_pct, rr = "BUY", int(60 + (score - 7.5) * 16), 0.018, 2.5
    elif score >= 5.5:
        verdict, confidence, stop_pct, rr = "WATCH", int(55 + (score - 5.5) * 10), 0.020, 2.0
    else:
        verdict, confidence, stop_pct, rr = "AVOID", int(65 + (5.5 - score) * 8), 0.022, 1.8

    entry = round(price * 1.001, 2)
    stop = round(entry * (1 - stop_pct), 2)
    target = round(entry + (entry - stop) * rr, 2)
    risk_per_share = round(entry - stop, 2)
    shares = max(1, int(dollar_risk / risk_per_share)) if risk_per_share > 0 else 10
    dollar_at_risk = round(risk_per_share * shares, 2)
    actual_rr = round((target - entry) / (entry - stop), 2) if entry != stop else rr

    rsi = technicals["rsi"]
    ma50 = technicals["ma50"]
    trend = "above" if price > ma50 else "below"

    reasoning = {
        "BUY": (
            f"{ticker} is trading {trend} the 50-day MA (${ma50}) with RSI at {rsi}, "
            f"indicating healthy momentum without being overbought. "
            f"ADX at {technicals.get('adx', 0)} confirms {"a developing" if technicals.get('adx', 0) >= 25 else "limited"} trend. "
            f"Bollinger %B at {technicals.get('bb_pct_b', 0.5):.2f} shows price is "
            f"{"extended" if technicals.get('bb_pct_b', 0.5) > 0.8 else "within normal range"}."
        ),
        "WATCH": (
            f"{ticker} shows mixed signals — RSI at {rsi} and price {trend} the 50-day MA. "
            f"ADX of {technicals.get('adx', 0)} suggests {"a" if technicals.get('adx', 0) >= 25 else "no clear"} trend. "
            f"Wait for stronger volume or a pattern breakout to confirm direction."
        ),
        "AVOID": (
            f"{ticker} presents unfavorable risk/reward. RSI at {rsi} and price {trend} 50-day MA. "
            f"Stochastic %K at {technicals.get('stoch_k', 50)} "
            f"{"is overbought" if technicals.get('stoch_k', 50) > 80 else "is not supportive"}. "
            f"OBV shows {technicals.get('obv_trend', 'Distribution')} — sit this one out."
        ),
    }[verdict]

    risk_warning = None
    if risk_pct > 2.0:
        risk_warning = f"Risk at {risk_pct}% exceeds standard 1–2% guideline — high risk."
    elif technicals.get("bb_bandwidth", 0) > 8:
        risk_warning = "Bollinger Bands are wide — elevated volatility, consider reducing size."

    patterns = technicals.get("patterns", [])
    pattern_str = f"Pattern: {patterns[0]['pattern']} ({patterns[0]['type']})" if patterns else "No pattern"

    volume_ratio = technicals.get("volume_ratio", 1.0)
    obv = technicals.get("obv_trend", "Neutral")
    adx_val = technicals.get("adx", 0)
    bb_bw = technicals.get("bb_bandwidth", 5)

    rsi_note = "oversold with bounce potential" if rsi < 35 else "healthy range with room to run"
    vol_note = "strong conviction behind move" if volume_ratio >= 1.5 else "watch for volume pickup on entry"
    ma_note = "trend alignment supports long bias" if trend == "above" else "potential mean-reversion toward MA"
    adx_note = "continuation risk if trend reverses suddenly" if adx_val >= 25 else "no strong trend — choppy conditions possible"
    bb_note = "elevated volatility widens stop requirements" if bb_bw > 7 else "normal volatility environment"
    obv_note = "institutional selling pressure present" if obv == "Distribution" else "monitor for distribution shift"

    bull_case = [
        f"RSI at {rsi} — {rsi_note}",
        f"Volume at {volume_ratio:.1f}x average — {vol_note}",
        f"Price {trend} 50-day MA (${ma50}) — {ma_note}",
    ]
    bear_case = [
        f"ADX at {adx_val} — {adx_note}",
        f"BB bandwidth at {bb_bw:.1f}% — {bb_note}",
        f"OBV showing {obv} — {obv_note}",
    ]

    return {
        "verdict": verdict,
        "confidence": confidence,
        "reasoning": reasoning,
        "entry_price": entry,
        "stop_loss": stop,
        "target": target,
        "risk_reward": actual_rr,
        "shares": shares,
        "dollar_at_risk": dollar_at_risk,
        "risk_warning": risk_warning,
        "technical_summary": (
            f"{'Bullish' if verdict == 'BUY' else 'Neutral' if verdict == 'WATCH' else 'Bearish'} — "
            f"RSI {rsi}, ADX {technicals.get('adx', 0)} ({technicals.get('adx_trend_strength', 'Weak')}), "
            f"Stoch %K {technicals.get('stoch_k', 50)}. {pattern_str}."
        ),
        "bull_case": bull_case,
        "bear_case": bear_case,
        "demo_mode": True,
    }


def get_mock_news_insights(news_items: list[dict]) -> list[dict]:
    insights = {
        "bullish": [
            "This development signals strong demand tailwinds that should support price appreciation.",
            "Positive catalyst that could attract institutional buying in the near term.",
        ],
        "bearish": [
            "Headwind that could weigh on near-term revenue and margin expectations.",
            "This regulatory pressure introduces meaningful uncertainty for future guidance.",
        ],
        "neutral": [
            "Sector-level development with limited direct impact on this specific name.",
            "Informational — monitor for secondary effects on the business model.",
        ],
    }
    rng = random.Random(42)
    for item in news_items:
        item["insight"] = rng.choice(insights[item["sentiment"]])
    return news_items
