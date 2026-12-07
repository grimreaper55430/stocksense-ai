from concurrent.futures import ThreadPoolExecutor, as_completed

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from datetime import datetime
from zoneinfo import ZoneInfo

from database import get_db
from models import ScanHistory, ScoreHistory
from mock_data import get_stock_score, _get_stock_info, get_technicals, _rng
from prompts import SCANNER_SCORE_PROMPT, render
from schwab_client import get_quote, get_quotes
from candles import get_candles
from indicators import compute_all_indicators, momentum_5d as calc_momentum_5d
from ai_client import call_claude_json
from universe import load_universe, get_volume_movers
from smart_money import get_insider_activity
from market_regime import get_market_regime, apply_regime_to_score

router = APIRouter()

CENTRAL_TZ = ZoneInfo("America/Chicago")

# ── Feature 4 tunables ──────────────────────────────────────────────────
MIN_PRICE = 2.0
MIN_VOLUME = 300_000
TOP_AI_CANDIDATES = 40
TOP_RESULTS = 20
QUOTE_CHUNK_SIZE = 100
SCANNER_MODEL = "claude-haiku-4-5-20251001"


def _ai_score(ticker: str, indicators: dict, stock: dict, market_regime: str = "UNKNOWN") -> dict | None:
    """Call Claude with the real SCANNER_SCORE_PROMPT rubric using live
    indicator values. Returns None if AI is unavailable or the response
    doesn't parse — caller falls back to the deterministic mock scorer."""
    try:
        prompt = render(
            SCANNER_SCORE_PROMPT,
            ticker=ticker,
            price=stock.get("price"),
            rsi=indicators.get("rsi"),
            momentum_5d=indicators.get("momentum_5d"),
            volume_ratio=stock.get("volume_ratio"),
            adx=indicators.get("adx"),
            plus_di=indicators.get("plus_di"),
            minus_di=indicators.get("minus_di"),
            stoch_k=indicators.get("stoch_k"),
            obv_trend=indicators.get("obv_trend"),
            support_distance=indicators.get("support_distance"),
            gap_pct=stock.get("gap_pct"),
            relative_strength=indicators.get("relative_strength_5d"),
            insider_summary="unavailable",
            market_regime=market_regime,
        )
        return call_claude_json(prompt, max_tokens=400, model=SCANNER_MODEL)
    except Exception as e:
        print(f"_ai_score error for {ticker}: {type(e).__name__}: {e}")
        return None


def _scan_universe() -> list[str]:
    """Merges the day's ticker universe with today's Schwab volume movers
    (deduped, universe order preserved)."""
    universe = load_universe()
    seen = set(universe)
    movers = [m for m in get_volume_movers() if m not in seen]
    return universe + movers


def _batch_quotes(symbols: list[str]) -> tuple[dict, bool]:
    """Fetches quotes in chunks of QUOTE_CHUNK_SIZE. Any chunk Schwab fails
    on falls back to mock per-symbol data (GG2 spirit) so Stage A never
    dies wholesale on one bad batch. Returns (quotes_by_ticker, used_mock)."""
    quotes: dict = {}
    used_mock = False
    for i in range(0, len(symbols), QUOTE_CHUNK_SIZE):
        chunk = symbols[i:i + QUOTE_CHUNK_SIZE]
        chunk_quotes = get_quotes(chunk)
        if chunk_quotes:
            quotes.update(chunk_quotes)
        else:
            used_mock = True
            for sym in chunk:
                t = get_technicals(sym)
                quotes[sym] = {
                    "price": t["current_price"],
                    "change": 0.0,
                    "change_pct": t["change_pct"],
                    "volume": t["volume"],
                    "open": t["current_price"],
                    "prev_close": t["prev_close"],
                }
    return quotes, used_mock


def _avg_volume(candles: list[dict]) -> float:
    volumes = [c["volume"] for c in candles]
    if not volumes:
        return 0.0
    window = volumes[-30:]
    return sum(window) / len(window)


def _pre_score(momentum_5d: float | None, rsi: float | None, volume_ratio: float | None) -> float:
    """Normalized blend used to rank Stage A survivors before the AI stage:
    momentum 40%, RSI distance from 50 (30%), volume vs average (30%)."""
    momentum_component = max(-1.0, min(1.0, (momentum_5d or 0.0) / 10.0))
    rsi_component = abs((rsi if rsi is not None else 50.0) - 50.0) / 50.0
    volume_component = max(0.0, min(1.0, (volume_ratio or 1.0) / 3.0))
    return round(0.40 * momentum_component + 0.30 * rsi_component + 0.30 * volume_component, 4)


@router.get("/run")
def run_scanner(db: Session = Depends(get_db)):
    """Two-stage scan funnel (Feature 4):
    Stage A — cheap price/volume filter + Python pre_score over the full
      universe, no AI calls.
    Stage B — AI scoring (ThreadPoolExecutor) on only the top
      TOP_AI_CANDIDATES survivors. Returns the top TOP_RESULTS by AI score.
    """
    regime = get_market_regime(db)

    symbols = _scan_universe()
    quotes, used_mock = _batch_quotes(symbols)

    zero_volume_count = sum(1 for q in quotes.values() if (q.get("volume") or 0) == 0)
    skip_volume_filter = len(quotes) > 0 and zero_volume_count / len(quotes) > 0.8
    if skip_volume_filter:
        print("[scanner] Market closed — skipping volume filter")

    spy_candles, _ = get_candles("SPY")
    spy_closes = [c["close"] for c in spy_candles] if spy_candles else []
    spy_momentum = calc_momentum_5d(spy_closes) if spy_closes else None

    candidates = []
    for ticker in symbols:
        quote = quotes.get(ticker)
        if not quote:
            print(f"[scanner] skipping {ticker}: no quote data")
            continue
        try:
            price = quote.get("price") or 0.0
            volume = quote.get("volume") or 0
            if price < MIN_PRICE or (not skip_volume_filter and volume < MIN_VOLUME):
                continue

            candles, source = get_candles(ticker)
            indicators = compute_all_indicators(candles) if candles else {}

            stock_momentum = indicators.get("momentum_5d")
            relative_strength_5d = (
                round(stock_momentum - spy_momentum, 2)
                if stock_momentum is not None and spy_momentum is not None
                else None
            )
            indicators["relative_strength_5d"] = relative_strength_5d

            avg_volume = _avg_volume(candles) if candles else 0.0
            volume_ratio = round(volume / avg_volume, 2) if avg_volume > 0 else 1.0

            if quote.get("open") and quote.get("prev_close"):
                gap_pct = round((quote["open"] - quote["prev_close"]) / quote["prev_close"] * 100, 2)
            else:
                gap_pct = 0.0

            info = _get_stock_info(ticker)
            stock = {
                "ticker": ticker,
                "company": info["company"],
                "sector": info["sector"],
                "price": round(price, 2),
                "change_pct": quote.get("change_pct", 0.0),
                "volume": volume,
                "avg_volume": int(avg_volume),
                "volume_ratio": volume_ratio,
                "gap_pct": gap_pct,
                "data_source": source,
            }
            pre_score = _pre_score(stock_momentum, indicators.get("rsi"), volume_ratio)
            candidates.append((pre_score, stock, indicators))
        except Exception as e:
            print(f"[scanner] skipping {ticker}: {e}")
            continue

    candidates.sort(key=lambda c: c[0], reverse=True)
    top_candidates = candidates[:TOP_AI_CANDIDATES]
    print(f"[scanner] universe: {len(symbols)}, Stage A survivors: {len(candidates)}, "
          f"Stage B candidates: {len(top_candidates)}")

    ai_scored = 0
    results = []
    with ThreadPoolExecutor(max_workers=5) as executor:
        future_to_entry = {
            executor.submit(_ai_score, stock["ticker"], indicators, stock, regime["regime"]): (stock, indicators)
            for _, stock, indicators in top_candidates
        }
        for future in as_completed(future_to_entry):
            stock, indicators = future_to_entry[future]
            try:
                ai_result = future.result()
            except Exception as e:
                print(f"[scanner] AI scoring failed for {stock['ticker']}: {e}")
                ai_result = None

            try:
                if ai_result and isinstance(ai_result, dict):
                    ai_scored += 1
                    score = float(ai_result.get("score", 5.0))
                    signal = ai_result.get("signal", "Watch")
                else:
                    score_data = get_stock_score(stock["ticker"])
                    score = score_data["score"]
                    signal = score_data["signal"]

                score, _ = apply_regime_to_score(score, regime["regime"])
                if regime["regime"] == "BEAR":
                    signal = f"{signal} [BEAR MARKET]"

                results.append({
                    "ticker": stock["ticker"],
                    "company": stock["company"],
                    "sector": stock["sector"],
                    "price": stock["price"],
                    "change_pct": stock["change_pct"],
                    "volume": stock["volume"],
                    "avg_volume": stock["avg_volume"],
                    "score": score,
                    "signal": signal,
                    "rsi": indicators.get("rsi") if indicators.get("rsi") is not None else 50.0,
                    "momentum_5d": indicators.get("momentum_5d") if indicators.get("momentum_5d") is not None else 0.0,
                    "gap_pct": stock["gap_pct"],
                    "volume_ratio": stock["volume_ratio"],
                    "relative_strength_5d": indicators.get("relative_strength_5d") or 0.0,
                    "volume_spike": stock["volume_ratio"] > 2.0,
                    "data_source": stock["data_source"],
                })
            except Exception as e:
                print(f"[scanner] skipping {stock['ticker']} — failed to assemble result: {type(e).__name__}: {e}")
                continue

    print(f"AI scored {ai_scored} stocks")

    # R3 — accountability log: every Stage B result, not just the top
    # TOP_RESULTS shown to the user. INSERT OR IGNORE on (symbol, date) so
    # re-scans the same day never duplicate (uq_score_symbol_date).
    if results:
        today = datetime.now(CENTRAL_TZ).strftime("%Y-%m-%d")
        rows = [
            {
                "symbol": r["ticker"],
                "date": today,
                "ai_score": r["score"],
                "price_at_score": r["price"],
            }
            for r in results
        ]
        stmt = sqlite_insert(ScoreHistory.__table__).values(rows).prefix_with("OR IGNORE")
        db.execute(stmt)
        db.commit()

    results.sort(key=lambda x: x["score"], reverse=True)
    top_results = results[:TOP_RESULTS]

    # Feature 5 — insider activity for the top TOP_RESULTS only (not all
    # Stage B candidates), keeping Finnhub calls <= TOP_RESULTS per scan.
    smart_money_count = 0
    for r in top_results:
        insider = get_insider_activity(r["ticker"])
        r["smart_money"] = insider
        if insider is not None:
            smart_money_count += 1
    print(f"[scanner] smart money data for {smart_money_count}/{len(top_results)} results")

    # DB: Persistent SQLite storage — single batched upsert (N+1 fix, audit M3)
    tickers = [r["ticker"] for r in top_results]
    existing_rows = {
        row.ticker: row
        for row in db.query(ScanHistory).filter(ScanHistory.ticker.in_(tickers)).all()
    } if tickers else {}
    for r in top_results:
        existing = existing_rows.get(r["ticker"])
        if existing:
            existing.score = r["score"]
            existing.signal = r["signal"]
            existing.timestamp = datetime.utcnow()
        else:
            db.add(ScanHistory(ticker=r["ticker"], score=r["score"], signal=r["signal"]))
    db.commit()

    banner = "Market closed or data unavailable — showing last known data." if used_mock else None
    return {
        "stocks": top_results,
        "scanned_at": datetime.utcnow().isoformat(),
        "banner": banner,
        "market_regime": regime["regime"],
    }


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

    quote = get_quote(ticker)
    if quote and quote.get("open") and quote.get("prev_close"):
        gap_pct = round((quote["open"] - quote["prev_close"]) / quote["prev_close"] * 100, 2)
    else:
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
