"""
Feature 6 — Polygon.io news alerts for open trades.

Fallback/caching design:
- TickerNewsMeta.last_fetched_at drives a 30-minute "serve from cache only"
  window per ticker (models.py TickerNewsMeta.is_fresh) — inside that window,
  zero Polygon calls happen for that ticker.
- Outside the window, fetch live from Polygon and insert only new
  article_ids into NewsCache — existing rows are never re-fetched or
  re-classified (sentiment is stored once per article_id).
- Sentiment: ONE Haiku call per ticker (NEWS_IMPACT_PROMPT, per addendum
  A1/A14), covering every newly-inserted article in that ticker's batch —
  never one call per headline.
- Global rate limiter (GG7): MIN_SECONDS_BETWEEN_POLYGON_CALLS between any
  two live Polygon calls, tracked with a module-level timestamp. On a 429,
  the ticker falls back to whatever is already cached and a cooldown
  window suppresses further live calls for COOLDOWN_SECONDS_ON_429.
- Cold start: at most MAX_COLD_TICKERS_PER_REQUEST tickers fetch live per
  request; the rest serve from cache (possibly empty on a true cold start).

Uses the shared SessionLocal session pattern (GG8) — never opens raw
sqlite3. Never touches schwab_auth.py (GG1).
"""

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from sqlalchemy.exc import IntegrityError

from ai_client import ai_enabled, call_claude_json
from database import SessionLocal
from models import NewsCache, Trade, TickerNewsMeta
from prompts import NEWS_IMPACT_PROMPT, render

load_dotenv(Path(__file__).resolve().parent / ".env")

MIN_SECONDS_BETWEEN_POLYGON_CALLS = 13
CACHE_FRESH_MINUTES = 30
MAX_COLD_TICKERS_PER_REQUEST = 4
COOLDOWN_SECONDS_ON_429 = 60
ARTICLES_PER_TICKER = 10
BEARISH_RECENT_HOURS = 48

_last_polygon_call = 0.0
_cooldown_until = 0.0


def _polygon_key() -> str:
    return os.getenv("POLYGON_API_KEY", "")


def get_open_trade_tickers(db) -> list[str]:
    """Distinct tickers with an open trade, alphabetical for stable output."""
    rows = db.query(Trade.ticker).filter(Trade.status == "open").distinct().all()
    return sorted({r[0] for r in rows})


def _rate_limit_wait() -> None:
    """Sleeps just enough that consecutive live Polygon calls stay
    MIN_SECONDS_BETWEEN_POLYGON_CALLS apart (GG7)."""
    global _last_polygon_call
    elapsed = time.time() - _last_polygon_call
    if elapsed < MIN_SECONDS_BETWEEN_POLYGON_CALLS:
        time.sleep(MIN_SECONDS_BETWEEN_POLYGON_CALLS - elapsed)
    _last_polygon_call = time.time()


def _fetch_polygon_news(ticker: str) -> list[dict] | None:
    """Live Polygon fetch. None on missing key, active cooldown, non-200,
    or any exception — caller falls back to serving whatever is cached."""
    global _cooldown_until
    key = _polygon_key()
    if not key:
        return None
    if time.time() < _cooldown_until:
        return None

    _rate_limit_wait()
    try:
        r = requests.get(
            "https://api.polygon.io/v2/reference/news",
            params={
                "ticker": ticker,
                "limit": ARTICLES_PER_TICKER,
                "order": "desc",
                "sort": "published_utc",
                "apiKey": key,
            },
            timeout=15,
        )
    except Exception as e:
        print(f"[news] Polygon fetch failed for {ticker}: {e}")
        return None

    if r.status_code == 429:
        _cooldown_until = time.time() + COOLDOWN_SECONDS_ON_429
        print(f"[news] Polygon 429 for {ticker} — cooling down {COOLDOWN_SECONDS_ON_429}s, serving cache")
        return None
    if r.status_code != 200:
        print(f"[news] Polygon returned {r.status_code} for {ticker}")
        return None

    return r.json().get("results", [])


def _parse_published(s: str | None):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def _classify_sentiment(ticker: str, articles: list[dict]) -> dict:
    """One Haiku call for the whole batch. `articles` is a list of
    {"id", "title", "description"}. Returns {article_id: {"sentiment",
    "reason"}}. Any failure (AI disabled, non-list response, parse error)
    marks the entire batch neutral rather than crashing or re-calling
    per-headline."""
    if not articles:
        return {}
    if not ai_enabled():
        return {a["id"]: {"sentiment": "neutral", "reason": "AI disabled"} for a in articles}

    prompt = render(NEWS_IMPACT_PROMPT, ticker=ticker, articles_json=json.dumps(articles))
    result = call_claude_json(prompt, max_tokens=800)
    if not isinstance(result, list):
        print(f"[news] sentiment parse failed for {ticker} — marking batch neutral")
        return {a["id"]: {"sentiment": "neutral", "reason": "parse failed"} for a in articles}

    out = {}
    for item in result:
        aid = item.get("id")
        if not aid:
            continue
        out[aid] = {
            "sentiment": item.get("sentiment", "neutral"),
            "reason": item.get("reason", ""),
        }
    for a in articles:
        if a["id"] not in out:
            out[a["id"]] = {"sentiment": "neutral", "reason": "missing from AI response"}
    return out


def _refresh_ticker(db, ticker: str) -> None:
    """Fetches live Polygon news for `ticker`, inserts only new article_ids,
    classifies sentiment for that new batch in one call, and stamps
    TickerNewsMeta so the next request within CACHE_FRESH_MINUTES serves
    from cache only. Never raises — logs and returns on any failure."""
    try:
        raw = _fetch_polygon_news(ticker)
        if raw is None:
            return

        existing_ids = {
            row[0] for row in
            db.query(NewsCache.article_id).filter(NewsCache.ticker == ticker).all()
        }
        new_items = [item for item in raw if item.get("id") and item["id"] not in existing_ids]

        if new_items:
            payload = [
                {"id": item["id"], "title": item.get("title", ""), "description": item.get("description") or ""}
                for item in new_items
            ]
            sentiments = _classify_sentiment(ticker, payload)
            for item in new_items:
                aid = item["id"]
                s = sentiments.get(aid, {})
                publisher = (item.get("publisher") or {}).get("name", "")
                db.add(NewsCache(
                    article_id=aid,
                    ticker=ticker,
                    headline=item.get("title", ""),
                    source=publisher,
                    published_utc=_parse_published(item.get("published_utc")),
                    url=item.get("article_url", ""),
                    sentiment=s.get("sentiment", "neutral"),
                    reason=s.get("reason", ""),
                ))

        meta = db.query(TickerNewsMeta).filter(TickerNewsMeta.ticker == ticker).first()
        if meta is None:
            meta = TickerNewsMeta(ticker=ticker)
            db.add(meta)
        meta.last_fetched_at = datetime.utcnow()

        try:
            db.commit()
        except IntegrityError:
            db.rollback()
    except Exception as e:
        db.rollback()
        print(f"[news] _refresh_ticker({ticker}) failed: {e}")


def get_news_for_open_trades() -> dict:
    """Entry point for GET /api/news/open-trades. Returns:
    {"tickers": {SYM: {"articles": [...], "has_bearish_recent": bool}},
     "generated_at": iso8601, "polygon_key_present": bool}
    """
    db = SessionLocal()
    try:
        tickers = get_open_trade_tickers(db)
        cold_fetches = 0
        now = datetime.utcnow()

        for ticker in tickers:
            meta = db.query(TickerNewsMeta).filter(TickerNewsMeta.ticker == ticker).first()
            if meta and meta.is_fresh(CACHE_FRESH_MINUTES):
                continue
            if cold_fetches >= MAX_COLD_TICKERS_PER_REQUEST:
                continue
            cold_fetches += 1
            _refresh_ticker(db, ticker)

        cutoff = now.replace(tzinfo=timezone.utc) - timedelta(hours=BEARISH_RECENT_HOURS)
        tickers_out = {}
        for ticker in tickers:
            rows = (
                db.query(NewsCache)
                .filter(NewsCache.ticker == ticker)
                .order_by(NewsCache.published_utc.desc())
                .limit(ARTICLES_PER_TICKER)
                .all()
            )
            has_bearish_recent = any(
                r.sentiment == "bearish" and r.published_utc
                and r.published_utc.replace(tzinfo=timezone.utc) >= cutoff
                for r in rows
            )
            tickers_out[ticker] = {
                "articles": [r.to_dict() for r in rows],
                "has_bearish_recent": has_bearish_recent,
            }

        return {
            "tickers": tickers_out,
            "generated_at": now.isoformat() + "Z",
            "polygon_key_present": bool(_polygon_key()),
        }
    finally:
        db.close()
