from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Index, Boolean, UniqueConstraint
from sqlalchemy.orm import declarative_base
from datetime import datetime
import json

Base = declarative_base()


class WatchlistItem(Base):
    __tablename__ = "watchlist"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), unique=True, index=True, nullable=False)
    company = Column(String(100), nullable=False)
    date_added = Column(DateTime, default=datetime.utcnow)
    notes = Column(Text, default="")
    ai_score = Column(Float, default=0.0)


class Trade(Base):
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), index=True, nullable=False)
    company = Column(String(100), nullable=False)
    entry_price = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    target = Column(Float, nullable=False)
    shares = Column(Integer, nullable=False)
    date_opened = Column(DateTime, default=datetime.utcnow)
    date_closed = Column(DateTime, nullable=True)
    status = Column(String(10), default="open")
    pnl = Column(Float, default=0.0)
    ai_feedback = Column(Text, default="")
    current_price = Column(Float, default=0.0)
    r_multiple = Column(Float, nullable=True)
    setup_type = Column(String(50), default="")


class ScanHistory(Base):
    __tablename__ = "scan_history"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(10), index=True, nullable=False)
    score = Column(Float, nullable=False)
    signal = Column(String(50), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)


class UserSettings(Base):
    __tablename__ = "user_settings"

    # DB: Persistent SQLite storage — single-row global settings (id=1 always)
    id = Column(Integer, primary_key=True, default=1)
    account_size = Column(Float, default=100000.0)
    risk_pct = Column(Float, default=1.0)
    updated_at = Column(DateTime, default=datetime.utcnow)
# ══════════════════════════════════════════════════════════════════════
# APPEND EVERYTHING BELOW THIS BANNER TO THE END OF backend/models.py
# ══════════════════════════════════════════════════════════════════════
#
# STEP 1 — update the import line at the TOP of models.py. Replace:
#     from sqlalchemy import Column, Integer, String, Float, DateTime, Text
# with:
#     from sqlalchemy import (Column, Integer, String, Float, DateTime,
#                             Text, Index, UniqueConstraint)
#     import json
#
# STEP 2 — paste the classes below AFTER the existing UserSettings class.
#
# STEP 3 — main.py registration: NO new lines are strictly required.
#   main.py already does `from models import UserSettings`, which imports
#   the whole models module, so every class below registers on the shared
#   Base before create_tables() runs Base.metadata.create_all(). For
#   readability you MAY change that import to:
#     from models import UserSettings  # noqa: F401 — importing models registers all tables
#   Verify after restart (run from the backend folder):
#     python -c "from database import engine; from sqlalchemy import inspect; print(sorted(inspect(engine).get_table_names()))"
#   Expected to now include: candle_cache, insider_cache, news_cache,
#   ticker_news_meta, score_history, market_regime_cache.
#
# NOTE ON `watchlist` (Recommendation R6): the table ALREADY EXISTS as
#   WatchlistItem at the top of models.py — do NOT add a second model
#   with __tablename__ = "watchlist" (SQLAlchemy raises a duplicate-table
#   error at import). R6 is frontend + routes work on the existing table.
#   If you want to track who added each ticker (you vs. your dad), add
#   this column to the EXISTING WatchlistItem class:
#       added_by = Column(String(20), default="")
#   ...and because create_all() never alters existing tables, apply it
#   once by hand (from the backend folder, with the app stopped):
#     python -c "from database import engine; engine.connect().exec_driver_sql(\"ALTER TABLE watchlist ADD COLUMN added_by VARCHAR(20) DEFAULT ''\").close()"
#
# NOTE ON __repr__: the existing models have none; new models include
#   them for debuggability. Harmless difference — add them to the old
#   models too if you want consistency.
# ══════════════════════════════════════════════════════════════════════


class CandleCache(Base):
    """Feature 1 — one row per symbol holding today's daily-candle history."""
    __tablename__ = "candle_cache"

    # DB: Persistent SQLite storage — daily cache, upserted once per trading day
    symbol = Column(String(12), primary_key=True, index=True)
    fetched_date = Column(String(10), nullable=False, index=True)  # 'YYYY-MM-DD' America/Chicago
    candles_json = Column(Text, nullable=False, default="[]")
    updated_at = Column(DateTime, default=datetime.utcnow)

    def candles(self) -> list:
        """Decode the cached candle list ([] if empty/corrupt)."""
        try:
            return json.loads(self.candles_json or "[]")
        except Exception:
            return []

    def set_candles(self, candles: list, fetched_date: str) -> None:
        self.candles_json = json.dumps(candles)
        self.fetched_date = fetched_date
        self.updated_at = datetime.utcnow()

    def is_fresh(self, today_str: str) -> bool:
        return self.fetched_date == today_str

    def __repr__(self):
        return f"<CandleCache {self.symbol} fetched={self.fetched_date} n={len(self.candles())}>"


class InsiderCache(Base):
    """Feature 5 — daily-cached SEC Form 4 insider summary per symbol (Finnhub)."""
    __tablename__ = "insider_cache"

    # DB: Persistent SQLite storage — same daily-cache pattern as candle_cache
    symbol = Column(String(12), primary_key=True, index=True)
    fetched_date = Column(String(10), nullable=False, index=True)  # 'YYYY-MM-DD' America/Chicago
    payload_json = Column(Text, nullable=False, default="{}")
    updated_at = Column(DateTime, default=datetime.utcnow)

    def payload(self) -> dict:
        """Decode {'insider_buys_30d', 'insider_sells_30d', 'net_shares_30d', 'last_buy'}."""
        try:
            return json.loads(self.payload_json or "{}")
        except Exception:
            return {}

    def set_payload(self, payload: dict, fetched_date: str) -> None:
        self.payload_json = json.dumps(payload)
        self.fetched_date = fetched_date
        self.updated_at = datetime.utcnow()

    def is_fresh(self, today_str: str) -> bool:
        return self.fetched_date == today_str

    def __repr__(self):
        return f"<InsiderCache {self.symbol} fetched={self.fetched_date}>"


class NewsCache(Base):
    """Feature 6 — one row per Polygon article; sentiment stored once, never re-classified."""
    __tablename__ = "news_cache"
    __table_args__ = (
        Index("ix_news_ticker_published", "ticker", "published_utc"),
    )

    # DB: Persistent SQLite storage
    article_id = Column(String(64), primary_key=True)  # Polygon article id
    ticker = Column(String(12), index=True, nullable=False)
    headline = Column(Text, nullable=False, default="")
    source = Column(String(100), default="")            # publisher name
    published_utc = Column(DateTime, nullable=True)
    url = Column(Text, default="")
    sentiment = Column(String(10), default="neutral")   # bullish / bearish / neutral
    reason = Column(String(255), default="")
    fetched_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.article_id,
            "ticker": self.ticker,
            "headline": self.headline,
            "source": self.source,
            "published_utc": self.published_utc.isoformat() + "Z" if self.published_utc else None,
            "url": self.url,
            "sentiment": self.sentiment,
            "reason": self.reason,
        }

    def __repr__(self):
        return f"<NewsCache {self.ticker} {self.article_id[:12]} {self.sentiment}>"


class TickerNewsMeta(Base):
    """Feature 6 — per-ticker 'last fetched' marker driving the 30-minute news cache."""
    __tablename__ = "ticker_news_meta"

    # DB: Persistent SQLite storage
    ticker = Column(String(12), primary_key=True, index=True)
    last_fetched_at = Column(DateTime, nullable=True)

    def is_fresh(self, max_age_minutes: int = 30) -> bool:
        if not self.last_fetched_at:
            return False
        return (datetime.utcnow() - self.last_fetched_at).total_seconds() < max_age_minutes * 60

    def __repr__(self):
        return f"<TickerNewsMeta {self.ticker} last={self.last_fetched_at}>"


class ScoreHistory(Base):
    """Recommendation R3 — every scan's AI score, later filled with the 5-trading-day
    forward price so score buckets can be judged against real outcomes."""
    __tablename__ = "score_history"
    __table_args__ = (
        UniqueConstraint("symbol", "date", name="uq_score_symbol_date"),
        Index("ix_score_date", "date"),
        Index("ix_score_unfilled", "forward_price_5d"),
    )

    # DB: Persistent SQLite storage — append-only accountability log
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(12), index=True, nullable=False)
    date = Column(String(10), nullable=False)            # 'YYYY-MM-DD' scan date (America/Chicago)
    ai_score = Column(Float, nullable=False)
    price_at_score = Column(Float, nullable=False)
    forward_price_5d = Column(Float, nullable=True)      # filled ~5 trading days later
    forward_return_pct = Column(Float, nullable=True)
    filled_at = Column(DateTime, nullable=True)

    @property
    def is_filled(self) -> bool:
        return self.forward_price_5d is not None

    def fill_forward(self, forward_price: float) -> None:
        self.forward_price_5d = forward_price
        if self.price_at_score:
            self.forward_return_pct = round(
                (forward_price - self.price_at_score) / self.price_at_score * 100, 2
            )
        self.filled_at = datetime.utcnow()

    def __repr__(self):
        return f"<ScoreHistory {self.symbol} {self.date} score={self.ai_score} filled={self.is_filled}>"


class MarketRegimeCache(Base):
    """Market regime feature — one row per day: SPY vs its 200-day SMA verdict."""
    __tablename__ = "market_regime_cache"

    # DB: Persistent SQLite storage — daily cache, same pattern as candle_cache
    date = Column(String(10), primary_key=True)          # 'YYYY-MM-DD' America/Chicago
    regime = Column(String(10), nullable=False)          # BULL / BEAR / CAUTION
    spy_price = Column(Float, nullable=False)
    sma_200 = Column(Float, nullable=False)
    sma_50 = Column(Float, nullable=True)
    distance_pct = Column(Float, nullable=False)         # % of SPY above/below the 200-day SMA
    message = Column(Text, default="")
    data_source = Column(String(10), default="schwab")   # schwab / cache / stale / mock
    updated_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "regime": self.regime,
            "spy_price": self.spy_price,
            "sma_200": self.sma_200,
            "sma_50": self.sma_50,
            "distance_pct": self.distance_pct,
            "message": self.message,
            "data_source": self.data_source,
            "updated_at": self.updated_at.isoformat() + "Z" if self.updated_at else None,
        }

    def __repr__(self):
        return f"<MarketRegimeCache {self.date} {self.regime} dist={self.distance_pct}%>"
