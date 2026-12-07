"""
Schwab API client — manual OAuth flow with graceful fallback.
All functions return None on failure so callers can fall back to mock data.
"""

import base64
import json
import os
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

_BASE_API_URL = "https://api.schwabapi.com"
_OAUTH_TOKEN_URL = f"{_BASE_API_URL}/v1/oauth/token"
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

    def movers(self, index: str, sort: Optional[str] = None, frequency: Optional[int] = None) -> requests.Response:
        params = {k: v for k, v in {"sort": sort, "frequency": frequency}.items() if v is not None}
        return self._session.get(f"{_BASE_API_URL}/marketdata/v1/movers/{index}", params=params, timeout=10)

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


def _refresh_access_token() -> Optional[str]:
    """POSTs the stored refresh_token to Schwab's OAuth endpoint and persists
    the refreshed tokens back to schwab_tokens.json. Returns the new
    access_token, or None on failure."""
    try:
        tokens = json.loads(_TOKENS_PATH.read_text())
        refresh_token = tokens.get("refresh_token")
        if not refresh_token:
            print("Schwab refresh failed: no refresh_token in schwab_tokens.json")
            return None

        app_key = os.getenv("SCHWAB_APP_KEY", "")
        app_secret = os.getenv("SCHWAB_APP_SECRET", "")
        if not app_key or not app_secret:
            print("Schwab refresh failed: SCHWAB_APP_KEY/SCHWAB_APP_SECRET not set")
            return None

        basic = base64.b64encode(f"{app_key}:{app_secret}".encode()).decode()
        response = requests.post(
            _OAUTH_TOKEN_URL,
            headers={
                "Authorization": f"Basic {basic}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            timeout=10,
        )
        if response.status_code != 200:
            print(f"Schwab refresh failed: status {response.status_code} — {response.text[:300]}")
            return None

        data = response.json()
        new_access_token = data.get("access_token")
        if not new_access_token:
            print("Schwab refresh failed: no access_token in response")
            return None

        tokens["access_token"] = new_access_token
        if data.get("refresh_token"):
            tokens["refresh_token"] = data["refresh_token"]
        _TOKENS_PATH.write_text(json.dumps(tokens, indent=2))
        print("Schwab: access token refreshed")
        return new_access_token
    except Exception as e:
        print(f"Schwab refresh error: {e}")
        return None


def _authed_get(method_name: str, *args, **kwargs) -> Optional[requests.Response]:
    """Calls client.<method_name>(*args, **kwargs), retrying exactly once
    after a token refresh if the first attempt 401s. Resets the module-level
    client cache if the retry also fails."""
    global _client
    client = _get_client()
    if not client:
        return None

    response = getattr(client, method_name)(*args, **kwargs)
    if response.status_code == 401:
        print(f"Schwab: 401 on {method_name}, refreshing access token...")
        new_token = _refresh_access_token()
        if new_token:
            _client = _ManualSchwabClient(new_token)
            response = getattr(_client, method_name)(*args, **kwargs)
            if response.status_code == 401:
                print(f"Schwab: retry on {method_name} still 401, resetting client")
                _client = None
        else:
            _client = None
    return response


def get_quote(ticker: str) -> Optional[dict]:
    """Returns {price, change, change_pct, volume, open, prev_close} or None on failure."""
    try:
        print(f"Schwab: fetching quote for {ticker}...")
        response = _authed_get("quote", ticker)
        if response is None:
            return None
        data = response.json()
        entry = data.get(ticker, {})
        q = entry.get("quote", {})
        if not q:
            return None
        extended = entry.get("extended", {}) or {}
        price = q.get("lastPrice") or q.get("mark") or q.get("closePrice") or extended.get("lastPrice") or 0.0
        return {
            "price": price,
            "change": q.get("netChange", 0.0),
            "change_pct": q.get("netPercentChange", 0.0),
            "volume": int(q.get("totalVolume", 0)),
            "open": q.get("openPrice", 0.0),
            "prev_close": q.get("closePrice", 0.0),
        }
    except Exception as e:
        print(f"Schwab get_quote error for {ticker}: {e}")
        return None


def get_quotes(tickers_list: list) -> Optional[dict]:
    """Returns dict keyed by ticker with {price, change, change_pct, volume, open, prev_close}, or None on failure."""
    try:
        print(f"Schwab: fetching quotes for {len(tickers_list)} tickers...")
        response = _authed_get("quotes", tickers_list)
        if response is None:
            return None
        print(f"Schwab quotes status: {response.status_code}")
        print(f"Schwab quotes response: {response.text[:500]}")
        data = response.json()
        results = {}
        for ticker, info in data.items():
            q = info.get("quote", {})
            if q:
                extended = info.get("extended", {}) or {}
                price = q.get("lastPrice") or q.get("mark") or q.get("closePrice") or extended.get("lastPrice") or 0.0
                results[ticker] = {
                    "price": price,
                    "change": q.get("netChange", 0.0),
                    "change_pct": q.get("netPercentChange", 0.0),
                    "volume": int(q.get("totalVolume", 0)),
                    "open": q.get("openPrice", 0.0),
                    "prev_close": q.get("closePrice", 0.0),
                }
        print(f"Schwab returned {len(results)} quotes")
        return results if results else None
    except Exception as e:
        print(f"Schwab get_quotes error: {e}")
        return None


def get_movers(index: str = "EQUITY_ALL", sort: str = "VOLUME", frequency: int = 0) -> Optional[list]:
    """Returns the day's top movers for `index` (list of {symbol, description,
    volume, lastPrice, netPercentChange, ...}), or None on failure/empty."""
    try:
        response = _authed_get("movers", index, sort=sort, frequency=frequency)
        if response is None:
            return None
        data = response.json()
        screeners = data.get("screeners")
        return screeners if screeners else None
    except Exception as e:
        print(f"Schwab get_movers error: {e}")
        return None


def get_full_quote(symbol: str) -> Optional[dict]:
    """Returns the raw per-symbol Schwab quote dict (with 'quote', 'reference',
    and 'extended' sub-objects) from the bulk /marketdata/v1/quotes endpoint,
    or None if the symbol key is absent from the response or the request fails.
    Feature 3 (stock search) — unlike get_quote(), this keeps the raw fields
    (52-week high/low, company description) instead of pre-shaping them."""
    try:
        response = _authed_get("quotes", symbol, fields="quote,reference")
        if response is None:
            return None
        data = response.json()
        return data.get(symbol)
    except Exception as e:
        print(f"Schwab get_full_quote error for {symbol}: {e}")
        return None


def get_price_history(ticker: str, interval: str = "1Y", aggregation: str = "1D") -> Optional[dict]:
    """
    Returns {"candles": [...], "time_format": "date"|"timestamp"} or None on failure.
    Candles: {time, open, high, low, close, volume}
    - time is a date string "YYYY-MM-DD" for daily/weekly data
    - time is a Unix timestamp (seconds) for intraday data
    """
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
            response = _authed_get(
                "price_history",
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
            response = _authed_get(
                "price_history",
                ticker,
                periodType=p_type,
                period=p_val,
                frequencyType=freq_type,
                frequency=1,
            )
            time_format = "date"

        if response is None:
            return None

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
