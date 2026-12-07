import os
import threading
from pathlib import Path
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import datetime

load_dotenv(dotenv_path=Path(__file__).parent / '.env')

from database import create_tables, get_db
from models import UserSettings
from mock_data import get_market_overview, get_all_stocks_summary
from routes import scanner, analysis, watchlist, journal, stock, scores, market
from candles import start_warm_thread, warm_status
from universe import load_universe
from news import get_news_for_open_trades
from score_tracker import fill_missing_returns


class SettingsUpdate(BaseModel):
    account_size: float | None = None
    risk_pct: float | None = None

app = FastAPI(title="StockSense AI", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scanner.router, prefix="/api/scanner", tags=["Scanner"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["Analysis"])
app.include_router(watchlist.router, prefix="/api/watchlist", tags=["Watchlist"])
app.include_router(journal.router, prefix="/api/journal", tags=["Journal"])
app.include_router(stock.router, prefix="/api/stock", tags=["Stock"])
app.include_router(scores.router, prefix="/api/scores", tags=["Scores"])
app.include_router(market.router, prefix="/api/market", tags=["Market"])

_score_fill_started = False


@app.on_event("startup")
def on_startup():
    # DB: Persistent SQLite storage — create tables on first run
    create_tables()
    print("StockSense AI started. Database ready.")
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if api_key and api_key != "placeholder":
        print("Anthropic API key detected — AI features enabled.")
    else:
        print("No ANTHROPIC_API_KEY found — running in demo mode with mock AI responses.")

    start_warm_thread(load_universe())

    # R3 — fill 5-day-forward returns once per process start (A11: guard
    # against uvicorn --reload double-firing startup work).
    global _score_fill_started
    if not _score_fill_started:
        _score_fill_started = True
        threading.Thread(target=fill_missing_returns, daemon=True).start()


@app.get("/api/candles/status")
def candles_status():
    """Progress of the background candle-cache warm-up thread."""
    return warm_status


@app.get("/api/health")
def health():
    key = os.getenv("ANTHROPIC_API_KEY", "")
    ai_enabled = bool(key) and key != "placeholder"
    return {
        "status": "ok",
        "ai_enabled": ai_enabled,
        "demo_mode": not ai_enabled,
    }


@app.get("/api/dashboard/overview")
def dashboard_overview():
    """Dashboard: market indices + portfolio summary."""
    # SWAP: Replace with Schwab API call here when ready
    return get_market_overview()


@app.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    """Return persistent user settings (account size, risk %)."""
    # DB: Persistent SQLite storage
    settings = db.query(UserSettings).filter(UserSettings.id == 1).first()
    if not settings:
        settings = UserSettings(id=1, account_size=100_000.0, risk_pct=1.0)
        db.add(settings)
        db.commit()
    return {"account_size": settings.account_size, "risk_pct": settings.risk_pct}


@app.put("/api/settings")
def update_settings(body: SettingsUpdate, db: Session = Depends(get_db)):
    """Persist user settings to the database."""
    # DB: Persistent SQLite storage
    settings = db.query(UserSettings).filter(UserSettings.id == 1).first()
    if not settings:
        settings = UserSettings(id=1, account_size=100_000.0, risk_pct=1.0)
        db.add(settings)
    if body.account_size is not None:
        settings.account_size = body.account_size
    if body.risk_pct is not None:
        settings.risk_pct = body.risk_pct
    settings.updated_at = datetime.utcnow()
    db.commit()
    return {"message": "Settings saved.", "account_size": settings.account_size, "risk_pct": settings.risk_pct}


@app.get("/api/news/open-trades")
def news_open_trades():
    """News alerts (Polygon.io) for tickers with an open paper trade."""
    return get_news_for_open_trades()


@app.get("/api/dashboard/picks")
def dashboard_picks():
    """AI top 5 picks for the day — highest-scored stocks from the scanner."""
    # SWAP: Replace with Schwab API call here when ready
    stocks = get_all_stocks_summary()
    top = sorted(stocks, key=lambda x: x["score"], reverse=True)[:5]

    picks = []
    for s in top:
        picks.append({
            "ticker": s["ticker"],
            "company": s["company"],
            "sector": s["sector"],
            "price": s["price"],
            "change_pct": s["change_pct"],
            "score": s["score"],
            "signal": s["signal"],
            "rsi": s["rsi"],
            "volume_ratio": s.get("volume_ratio", 1.0),
            "momentum_5d": s.get("momentum_5d", 0.0),
        })
    return {"picks": picks}
