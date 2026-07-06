from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from database import get_db
from models import WatchlistItem
from mock_data import get_stock_score, _get_stock_info, get_technicals

router = APIRouter()


class AddWatchlistRequest(BaseModel):
    ticker: str
    company: str = ""
    notes: str = ""


class UpdateNotesRequest(BaseModel):
    notes: str


@router.get("")
def get_watchlist(db: Session = Depends(get_db)):
    """Return all watchlist items with current price data."""
    # DB: Persistent SQLite storage
    items = db.query(WatchlistItem).order_by(WatchlistItem.date_added.desc()).all()
    results = []
    for item in items:
        t = get_technicals(item.ticker)
        results.append({
            "id": item.id,
            "ticker": item.ticker,
            "company": item.company,
            "date_added": item.date_added.isoformat(),
            "notes": item.notes,
            "ai_score": item.ai_score,
            "price": t["current_price"],
            "change_pct": t["change_pct"],
            "rsi": t["rsi"],
        })
    return results


@router.post("")
def add_to_watchlist(body: AddWatchlistRequest, db: Session = Depends(get_db)):
    """Add a ticker to the watchlist."""
    ticker = body.ticker.upper().strip()

    # DB: Persistent SQLite storage
    existing = db.query(WatchlistItem).filter(WatchlistItem.ticker == ticker).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"{ticker} is already on your watchlist.")

    info = _get_stock_info(ticker)
    score_data = get_stock_score(ticker)
    company = body.company or info["company"]

    item = WatchlistItem(
        ticker=ticker,
        company=company,
        notes=body.notes,
        ai_score=score_data["score"],
    )
    # DB: Persistent SQLite storage
    db.add(item)
    db.commit()
    db.refresh(item)

    return {"message": f"{ticker} added to watchlist.", "id": item.id}


@router.delete("/{ticker}")
def remove_from_watchlist(ticker: str, db: Session = Depends(get_db)):
    """Remove a ticker from the watchlist."""
    ticker = ticker.upper().strip()
    # DB: Persistent SQLite storage
    item = db.query(WatchlistItem).filter(WatchlistItem.ticker == ticker).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"{ticker} not found in watchlist.")
    db.delete(item)
    db.commit()
    return {"message": f"{ticker} removed from watchlist."}


@router.put("/{ticker}/notes")
def update_notes(ticker: str, body: UpdateNotesRequest, db: Session = Depends(get_db)):
    """Update personal notes for a watchlist item."""
    ticker = ticker.upper().strip()
    # DB: Persistent SQLite storage
    item = db.query(WatchlistItem).filter(WatchlistItem.ticker == ticker).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"{ticker} not found in watchlist.")
    item.notes = body.notes
    db.commit()
    return {"message": "Notes updated."}


@router.post("/{ticker}/check")
def recheck_stock(ticker: str, db: Session = Depends(get_db)):
    """Re-run scoring and update the AI score for a watchlist item."""
    ticker = ticker.upper().strip()
    # DB: Persistent SQLite storage
    item = db.query(WatchlistItem).filter(WatchlistItem.ticker == ticker).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"{ticker} not found in watchlist.")

    score_data = get_stock_score(ticker)
    t = score_data["technicals"]
    item.ai_score = score_data["score"]
    db.commit()

    return {
        "ticker": ticker,
        "score": score_data["score"],
        "signal": score_data["signal"],
        "price": t["current_price"],
        "change_pct": t["change_pct"],
        "rsi": t["rsi"],
    }
