"""
Schwab API client — manual OAuth flow with graceful fallback.
All functions return None on failure so callers can fall back to mock data.
"""

import json
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests

_BASE_API_URL = "https://api.schwabapi.com"
_TOKENS_PATH = Path(__file__).parent / "schwab_tokens.json"

_client = None


class _ManualSchwabClient:
    """Minimal Schwab API client that authenticates with a manually obtained access token."""

    def __init__(self, access_token: str):
        self._session = requests.Session()
        self._session.headers.update({"Authorization": f"Bearer {access_token}"})

    def quote(self, symbol_id: str, fields: Optional[str] = None) -> requests.Response:
        params = {"fields": fields} if fields else {}
        return self._session.get(
            f"{_BASE_API_URL}/marketdata/v1/{urllib.parse.quote(symbol_id, safe='')}/quotes",
            params=params,
            timeout=10,
        )

    def quotes(self, symbols, fields: Optional[str] = None, indicative: bool = False) -> requests.Response:
        if isinstance(symbols, list):
            symbols = ",".join(symbols)
        params = {"symbols": symbols, "indicative": indicative}
        if fields:
            params["fields"] = fields
        return self._session.get(f"{_BASE_API_URL}/marketdata/v1/quotes", params=params, timeout=10)

    def price_history(self, symbol: str, periodType: Optional[str] = None, period: Optional[int] = None,
                       frequencyType: Optional[str] = None, frequency: Optional[int] = None,
                       needExtendedHoursData: Optional[bool] = None, needPreviousClose: Optional[bool] = None) -> requests.Response:
        params = {
            "symbol": symbol,
            "periodType": periodType,
            "period": period,
            "frequencyType": frequencyType,
            "frequency": frequency,
            "needExtendedHoursData": needExtendedHoursData,
            "needPreviousClose": needPreviousClose,
        }
        params = {k: v for k, v in params.items() if v is not None}
        return self._session.get(f"{_BASE_API_URL}/marketdata/v1/pricehistory", params=params, timeout=10)


def _get_client():
    global _client
    if _client is not None:
        return _client
    try:
        if not _TOKENS_PATH.exists():
            print("Run python schwab_auth.py to authenticate")
            return None
        tokens = json.loads(_TOKENS_PATH.read_text())
        access_token = tokens.get("access_token")
        if not access_token:
            print("Run python schwab_auth.py to authenticate")
            return None

        _client = _ManualSchwabClient(access_token)
        return _client
    except Exception as e:
        print(f"Schwab client init failed: {e}")
        return None


def get_quote(ticker: str) -> Optional[dict]:
    """Returns {price, change, change_pct, volume} or None on failure."""
    client = _get_client()
    if not client:
        return None
    try:
        print(f"Schwab: fetching quote for {ticker}...")
        response = client.quote(ticker)
        data = response.json()
        entry = data.get(ticker, {})
        q = entry.get("quote", {})
        if not q:
            return None
        extended = entry.get("extended", {}) or {}
        price = q.get("closePrice") or extended.get("lastPrice") or q.get("lastPrice") or q.get("mark") or 0.0
        return {
            "price": price,
            "change": q.get("netChange", 0.0),
            "change_pct": q.get("netPercentChangeInDouble", 0.0),
            "volume": int(q.get("totalVolume", 0)),
        }
    except Exception as e:
        print(f"Schwab get_quote error for {ticker}: {e}")
        return None


def get_quotes(tickers_list: list) -> Optional[dict]:
    """Returns dict keyed by ticker with {price, change, change_pct, volume}, or None on failure."""
    client = _get_client()
    if not client:
        return None
    try:
        print(f"Schwab: fetching quotes for {len(tickers_list)} tickers...")
        response = client.quotes(tickers_list)
        print(f"Schwab quotes status: {response.status_code}")
        print(f"Schwab quotes response: {response.text[:500]}")
        data = response.json()
        results = {}
        for ticker, info in data.items():
            q = info.get("quote", {})
            if q:
                extended = info.get("extended", {}) or {}
                price = q.get("closePrice") or extended.get("lastPrice") or q.get("lastPrice") or q.get("mark") or 0.0
                results[ticker] = {
                    "price": price,
                    "change": q.get("netChange", 0.0),
                    "change_pct": q.get("netPercentChangeInDouble", 0.0),
                    "volume": int(q.get("totalVolume", 0)),
                }
        print(f"Schwab returned {len(results)} quotes")
        return results if results else None
    except Exception as e:
        print(f"Schwab get_quotes error: {e}")
        return None


def get_price_history(ticker: str, interval: str = "1Y", aggregation: str = "1D") -> Optional[dict]:
    """
    Returns {"candles": [...], "time_format": "date"|"timestamp"} or None on failure.
    Candles: {time, open, high, low, close, volume}
    - time is a date string "YYYY-MM-DD" for daily/weekly data
    - time is a Unix timestamp (seconds) for intraday data
    """
    client = _get_client()
    if not client:
        return None
    try:
        is_intraday = aggregation in ("1min", "2min", "5min", "10min", "15min", "30min")
        is_hourly = aggregation in ("1H", "2H", "4H")

        if is_intraday or is_hourly:
            freq_minutes = {
                "1min": 1, "2min": 2, "5min": 5, "10min": 10,
                "15min": 15, "30min": 30, "1H": 60, "2H": 60, "4H": 60,
            }.get(aggregation, 5)
            day_map = {"Today": 1, "5D": 5, "1M": 10, "3M": 10, "6M": 10}
            period_days = day_map.get(interval, 1)
            response = client.price_history(
                ticker,
                periodType="day",
                period=period_days,
                frequencyType="minute",
                frequency=freq_minutes,
                needExtendedHoursData=False,
            )
            time_format = "timestamp"
        else:
            freq_type = "weekly" if aggregation in ("1W",) else "daily"
            period_map = {
                "1M": ("month", 1), "3M": ("month", 3), "6M": ("month", 6),
                "1Y": ("year", 1), "2Y": ("year", 2), "5Y": ("year", 5),
                "Max": ("year", 20),
            }
            p_type, p_val = period_map.get(interval, ("year", 1))
            response = client.price_history(
                ticker,
                periodType=p_type,
                period=p_val,
                frequencyType=freq_type,
                frequency=1,
            )
            time_format = "date"

        data = response.json()
        if data.get("empty", True) or not data.get("candles"):
            return None

        candles = []
        for c in data["candles"]:
            ms = c["datetime"]
            if time_format == "timestamp":
                t = ms // 1000
            else:
                t = datetime.utcfromtimestamp(ms / 1000).strftime("%Y-%m-%d")
            candles.append({
                "time": t,
                "open": round(float(c["open"]), 2),
                "high": round(float(c["high"]), 2),
                "low": round(float(c["low"]), 2),
                "close": round(float(c["close"]), 2),
                "volume": int(c["volume"]),
            })

        return {"candles": candles, "time_format": time_format}
    except Exception as e:
        print(f"Schwab get_price_history error for {ticker}: {e}")
        return None
