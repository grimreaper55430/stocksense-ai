import os
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime

from database import get_db
from models import ScanHistory
from mock_data import get_all_stocks_summary, get_stock_score, _get_stock_info, get_technicals, _rng, used_mock_data
from prompts import SCANNER_SCORE_PROMPT

router = APIRouter()


def _ai_score(ticker: str, technicals: dict, news_sentiment: float = 0.0) -> dict | None:
    """Call Claude to score a stock. Returns None if AI unavailable."""
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key or api_key == "placeholder":
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        prompt = SCANNER_SCORE_PROMPT.format(
            ticker=ticker,
            rsi=technicals["rsi"],
            momentum_5d=technicals["momentum_5d"],
            volume_ratio=technicals["volume_ratio"],
            support_distance=technicals["support_distance"],
            news_sentiment=news_sentiment,
        )
        message = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}],
        )
        text = message.content[0].text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text)
    except Exception:
        return None


@router.get("/run")
def run_scanner(db: Session = Depends(get_db)):
    """Score all 50 stocks and return sorted results."""
    print("Scanner endpoint hit")
    stocks = get_all_stocks_summary()
    results = []

    for stock in stocks:
        ticker = stock["ticker"]
        score_data = get_stock_score(ticker)
        score = score_data["score"]
        signal = score_data["signal"]

        # DB: Persistent SQLite storage
        existing = db.query(ScanHistory).filter(ScanHistory.ticker == ticker).first()
        if existing:
            existing.score = score
            existing.signal = signal
            existing.timestamp = datetime.utcnow()
        else:
            db.add(ScanHistory(ticker=ticker, score=score, signal=signal))

        results.append({
            "ticker": ticker,
            "company": stock["company"],
            "sector": stock["sector"],
            "price": stock["price"],
            "change_pct": stock["change_pct"],
            "volume": stock["volume"],
            "avg_volume": stock["avg_volume"],
            "score": score,
            "signal": signal,
            "rsi": stock["rsi"],
            "momentum_5d": stock["momentum_5d"],
            "gap_pct": stock.get("gap_pct", 0.0),
            "volume_ratio": stock.get("volume_ratio", 1.0),
            "relative_strength_5d": stock.get("relative_strength_5d", 0.0),
            "volume_spike": stock.get("volume_ratio", 1.0) > 2.0,
        })

    db.commit()
    results.sort(key=lambda x: x["score"], reverse=True)
    banner = "Market closed or data unavailable — showing last known data." if used_mock_data() else None
    return {"stocks": results, "scanned_at": datetime.utcnow().isoformat(), "banner": banner}


@router.get("/manual/{ticker}")
def manual_scan(ticker: str, db: Session = Depends(get_db)):
    """Score a single ticker entered manually by the user."""
    ticker = ticker.upper().strip()
    info = _get_stock_info(ticker)
    score_data = get_stock_score(ticker)
    t = score_data["technicals"]

    # DB: Persistent SQLite storage
    existing = db.query(ScanHistory).filter(ScanHistory.ticker == ticker).first()
    if existing:
        existing.score = score_data["score"]
        existing.signal = score_data["signal"]
        existing.timestamp = datetime.utcnow()
    else:
        db.add(ScanHistory(ticker=ticker, score=score_data["score"], signal=score_data["signal"]))
    db.commit()

    rng_inst = _rng(ticker + "gap")
    gap_pct = round(t["change_pct"] * 0.4 + rng_inst.uniform(-0.3, 0.3), 2)
    relative_strength_5d = round(t["momentum_5d"] - t["momentum_5d"] * 0.6, 2)
    volume_ratio = t["volume_ratio"]

    return {
        "ticker": ticker,
        "company": info["company"],
        "sector": info["sector"],
        "price": t["current_price"],
        "change_pct": t["change_pct"],
        "volume": t["volume"],
        "avg_volume": t["avg_volume"],
        "score": score_data["score"],
        "signal": score_data["signal"],
        "rsi": t["rsi"],
        "momentum_5d": t["momentum_5d"],
        "gap_pct": gap_pct,
        "volume_ratio": volume_ratio,
        "relative_strength_5d": relative_strength_5d,
        "volume_spike": volume_ratio > 2.0,
    }


@router.get("/history")
def scan_history(db: Session = Depends(get_db), limit: int = 50):
    """Return the most recent scan results from the database."""
    # DB: Persistent SQLite storage
    rows = (
        db.query(ScanHistory)
        .order_by(ScanHistory.timestamp.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "ticker": r.ticker,
            "score": r.score,
            "signal": r.signal,
            "timestamp": r.timestamp.isoformat(),
        }
        for r in rows
    ]
