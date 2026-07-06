import os
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime
from typing import Optional

from database import get_db
from models import Trade
from mock_data import get_technicals, _get_stock_info
from prompts import TRADE_FEEDBACK_PROMPT

router = APIRouter()


class LogTradeRequest(BaseModel):
    ticker: str
    company: str = ""
    entry_price: float
    stop_loss: float
    target: float
    shares: int
    current_price: float = 0.0
    setup_type: str = ""


class CloseTradeRequest(BaseModel):
    close_price: float


def _get_ai_feedback(trade: Trade) -> str | None:
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key or api_key == "placeholder":
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        rr = round((trade.target - trade.entry_price) / max(trade.entry_price - trade.stop_loss, 0.01), 2)
        prompt = TRADE_FEEDBACK_PROMPT.format(
            ticker=trade.ticker,
            company=trade.company,
            entry_price=trade.entry_price,
            stop_loss=trade.stop_loss,
            target=trade.target,
            shares=trade.shares,
            status=trade.status,
            pnl=round(trade.pnl, 2),
            risk_reward=rr,
            date_opened=trade.date_opened.strftime("%Y-%m-%d") if trade.date_opened else "N/A",
            date_closed=trade.date_closed.strftime("%Y-%m-%d") if trade.date_closed else "Still open",
        )
        message = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        text = message.content[0].text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        result = json.loads(text)
        return result.get("feedback", "") + f"\n\nGrade: {result.get('grade', 'N/A')} | Key Lesson: {result.get('key_lesson', '')}"
    except Exception:
        return None


def _mock_feedback(trade: Trade) -> str:
    rr = round((trade.target - trade.entry_price) / max(trade.entry_price - trade.stop_loss, 0.01), 2)
    pnl = trade.pnl

    if pnl > 0:
        return (
            f"Good work on {trade.ticker}! You closed this trade with a profit of ${pnl:.2f}, "
            f"which shows discipline in letting winners run. Your planned R:R of {rr}:1 was solid — "
            f"always aim for at least 2:1. For improvement, consider trailing your stop loss once "
            f"price moves in your favor to lock in gains sooner.\n\nGrade: B | Key Lesson: Stick to your plan and let your winners breathe."
        )
    elif pnl < 0:
        return (
            f"This trade on {trade.ticker} resulted in a loss of ${abs(pnl):.2f}. That's part of trading — "
            f"the key is whether you respected your stop loss. If you exited at your planned stop, "
            f"that's actually good discipline. Review whether the original setup met your criteria "
            f"(RSI, volume confirmation, R:R of at least 2:1). Not every trade wins; process is what matters.\n\nGrade: C | Key Lesson: Losses are tuition — make sure you learned something specific from this one."
        )
    else:
        return (
            f"This trade on {trade.ticker} is currently break-even. A neutral result is still "
            f"an opportunity to practice discipline. Re-evaluate the setup: does the thesis still hold? "
            f"If the reason you entered is no longer valid, consider exiting and redeploying capital "
            f"into a higher-conviction opportunity.\n\nGrade: B- | Key Lesson: Know your exit thesis before you enter — not just your stop and target."
        )


@router.get("")
def get_trades(db: Session = Depends(get_db)):
    """Return all logged trades with current P&L for open positions."""
    # DB: Persistent SQLite storage
    trades = db.query(Trade).order_by(Trade.date_opened.desc()).all()
    results = []
    for t in trades:
        if t.status == "open":
            live = get_technicals(t.ticker)
            current = live["current_price"]
            pnl = round((current - t.entry_price) * t.shares, 2)
        else:
            current = t.current_price
            pnl = t.pnl

        rr = round((t.target - t.entry_price) / max(t.entry_price - t.stop_loss, 0.01), 2)
        results.append({
            "id": t.id,
            "ticker": t.ticker,
            "company": t.company,
            "entry_price": t.entry_price,
            "stop_loss": t.stop_loss,
            "target": t.target,
            "shares": t.shares,
            "current_price": current,
            "date_opened": t.date_opened.isoformat(),
            "date_closed": t.date_closed.isoformat() if t.date_closed else None,
            "status": t.status,
            "pnl": pnl,
            "risk_reward": rr,
            "ai_feedback": t.ai_feedback,
            "r_multiple": t.r_multiple,
            "setup_type": t.setup_type or "",
        })
    return results


@router.post("")
def log_trade(body: LogTradeRequest, db: Session = Depends(get_db)):
    """Log a new paper trade."""
    ticker = body.ticker.upper().strip()
    info = _get_stock_info(ticker)
    company = body.company or info["company"]

    trade = Trade(
        ticker=ticker,
        company=company,
        entry_price=body.entry_price,
        stop_loss=body.stop_loss,
        target=body.target,
        shares=body.shares,
        current_price=body.current_price or body.entry_price,
        status="open",
        setup_type=body.setup_type,
    )
    # DB: Persistent SQLite storage
    db.add(trade)
    db.commit()
    db.refresh(trade)
    return {"message": f"Trade logged for {ticker}.", "id": trade.id}


@router.put("/{trade_id}/close")
def close_trade(trade_id: int, body: CloseTradeRequest, db: Session = Depends(get_db)):
    """Close a trade and calculate final P&L."""
    # DB: Persistent SQLite storage
    trade = db.query(Trade).filter(Trade.id == trade_id).first()
    if not trade:
        raise HTTPException(status_code=404, detail="Trade not found.")
    if trade.status == "closed":
        raise HTTPException(status_code=400, detail="Trade is already closed.")

    close_price = body.close_price
    pnl = round((close_price - trade.entry_price) * trade.shares, 2)
    stop_dist = max(trade.entry_price - trade.stop_loss, 0.01)
    r_multiple = round((close_price - trade.entry_price) / stop_dist, 2)
    trade.status = "closed"
    trade.date_closed = datetime.utcnow()
    trade.current_price = close_price
    trade.pnl = pnl
    trade.r_multiple = r_multiple
    db.commit()
    return {"message": "Trade closed.", "pnl": pnl, "close_price": close_price, "r_multiple": r_multiple}


@router.delete("/{trade_id}")
def delete_trade(trade_id: int, db: Session = Depends(get_db)):
    """Permanently delete a trade from the database."""
    # DB: Persistent SQLite storage
    trade = db.query(Trade).filter(Trade.id == trade_id).first()
    if not trade:
        raise HTTPException(status_code=404, detail="Trade not found.")
    db.delete(trade)
    db.commit()
    return {"message": f"Trade {trade_id} permanently deleted."}


@router.post("/{trade_id}/feedback")
def get_trade_feedback(trade_id: int, db: Session = Depends(get_db)):
    """Generate AI coaching feedback for a specific trade."""
    # DB: Persistent SQLite storage
    trade = db.query(Trade).filter(Trade.id == trade_id).first()
    if not trade:
        raise HTTPException(status_code=404, detail="Trade not found.")

    feedback = _get_ai_feedback(trade) or _mock_feedback(trade)
    trade.ai_feedback = feedback
    db.commit()
    return {"feedback": feedback, "demo_mode": not bool(os.getenv("ANTHROPIC_API_KEY", ""))}


@router.get("/stats")
def get_journal_stats(db: Session = Depends(get_db)):
    """Return aggregate stats: total trades, win rate, avg R:R, best/worst."""
    # DB: Persistent SQLite storage
    trades = db.query(Trade).all()
    if not trades:
        return {
            "total_trades": 0, "open_trades": 0, "closed_trades": 0,
            "win_rate": 0, "avg_rr": 0, "total_pnl": 0,
            "best_trade": None, "worst_trade": None,
        }

    closed = [t for t in trades if t.status == "closed"]
    winners = [t for t in closed if t.pnl > 0]
    win_rate = round(len(winners) / max(len(closed), 1) * 100, 1)
    rr_values = [
        round((t.target - t.entry_price) / max(t.entry_price - t.stop_loss, 0.01), 2)
        for t in trades
    ]
    avg_rr = round(sum(rr_values) / max(len(rr_values), 1), 2)
    total_pnl = round(sum(t.pnl for t in closed), 2)

    best = max(closed, key=lambda t: t.pnl, default=None)
    worst = min(closed, key=lambda t: t.pnl, default=None)

    setup_map: dict = {}
    for t in closed:
        st = t.setup_type or "Other"
        if st not in setup_map:
            setup_map[st] = {"trades": 0, "wins": 0}
        setup_map[st]["trades"] += 1
        if t.pnl > 0:
            setup_map[st]["wins"] += 1
    setup_breakdown = [
        {"setup": k, "trades": v["trades"], "win_rate": round(v["wins"] / v["trades"] * 100, 0)}
        for k, v in setup_map.items()
    ]

    return {
        "total_trades": len(trades),
        "open_trades": len([t for t in trades if t.status == "open"]),
        "closed_trades": len(closed),
        "win_rate": win_rate,
        "avg_rr": avg_rr,
        "total_pnl": total_pnl,
        "best_trade": {"ticker": best.ticker, "pnl": best.pnl} if best else None,
        "worst_trade": {"ticker": worst.ticker, "pnl": worst.pnl} if worst else None,
        "setup_breakdown": setup_breakdown,
    }
