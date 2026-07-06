import os
import json
from fastapi import APIRouter, HTTPException
from mock_data import (
    get_ohlcv_data, get_overview_data, get_technicals, get_stock_score,
    get_news, _get_stock_info, get_mock_ai_analysis, get_mock_news_insights,
    DEFAULT_AGGREGATION,
)
from prompts import STOCK_ANALYSIS_PROMPT, NEWS_SENTIMENT_PROMPT

router = APIRouter()


def _call_claude(prompt: str) -> str | None:
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key or api_key == "placeholder":
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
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
        return text
    except Exception as e:
        print(f"Claude API error: {e}")
        return None


@router.get("/{ticker}")
def get_analysis(
    ticker: str,
    account_size: float = 100_000.0,
    risk_pct: float = 1.0,
):
    """Full AI analysis — verdict, entry, stop, target, R:R, position sizing."""
    ticker = ticker.upper().strip()
    info = _get_stock_info(ticker)
    score_data = get_stock_score(ticker)
    t = score_data["technicals"]
    score = score_data["score"]
    signal = score_data["signal"]

    news_items = get_news(ticker)
    avg_news = sum(n["sentiment_score"] for n in news_items) / max(len(news_items), 1)

    patterns = t.get("patterns", [])
    pattern_text = (
        " | ".join(f"{p['pattern']} ({p['type']})" for p in patterns)
        if patterns else "None detected"
    )

    dollar_risk = account_size * risk_pct / 100

    ai_prompt = STOCK_ANALYSIS_PROMPT.format(
        ticker=ticker,
        company=info["company"],
        sector=info["sector"],
        price=t["current_price"],
        change_pct=t["change_pct"],
        rsi=t["rsi"],
        momentum_5d=t["momentum_5d"],
        macd_line=t["macd_line"],
        macd_signal=t["macd_signal"],
        macd_histogram=t["macd_histogram"],
        adx=t["adx"],
        adx_trend_strength=t["adx_trend_strength"],
        plus_di=t["adx_plus_di"],
        minus_di=t["adx_minus_di"],
        bb_upper=t["bb_upper"],
        bb_middle=t["bb_middle"],
        bb_lower=t["bb_lower"],
        bb_pct_b=t["bb_pct_b"],
        bb_bandwidth=t["bb_bandwidth"],
        atr=t["atr"],
        stoch_k=t["stoch_k"],
        stoch_d=t["stoch_d"],
        stoch_signal=t["stoch_signal"],
        ma20=t["ma20"],
        ma50=t["ma50"],
        ma200=t["ma200"],
        volume_ratio=t["volume_ratio"],
        obv_trend=t["obv_trend"],
        support_distance=t["support_distance"],
        patterns=pattern_text,
        news_sentiment=round(avg_news, 2),
        account_size=account_size,
        risk_pct=risk_pct,
        dollar_risk=round(dollar_risk, 2),
    )

    ai_result = None
    raw = _call_claude(ai_prompt)
    if raw:
        try:
            ai_result = json.loads(raw)
            ai_result["demo_mode"] = False
        except Exception:
            ai_result = None

    if ai_result is None:
        ai_result = get_mock_ai_analysis(ticker, t, score, account_size, risk_pct)

    return {
        "ticker": ticker,
        "company": info["company"],
        "sector": info["sector"],
        "score": score,
        "signal": signal,
        "technicals": t,
        "ai_analysis": ai_result,
    }


@router.get("/{ticker}/chart")
def get_chart_data(
    ticker: str,
    interval: str = "1Y",
    aggregation: str = "",
    from_date: str = "",
    to_date: str = "",
):
    """Return OHLCV data for the main candlestick chart."""
    ticker = ticker.upper().strip()
    agg = aggregation or DEFAULT_AGGREGATION.get(interval, "1D")
    result = get_ohlcv_data(
        ticker,
        interval=interval,
        aggregation=agg,
        from_date=from_date or None,
        to_date=to_date or None,
    )
    result["ticker"] = ticker
    result["interval"] = interval
    result["default_aggregation"] = DEFAULT_AGGREGATION
    return result


@router.get("/{ticker}/chart/overview")
def get_chart_overview(ticker: str):
    """Full daily history (Max) for the chart navigator bar."""
    ticker = ticker.upper().strip()
    result = get_overview_data(ticker)
    result["ticker"] = ticker
    return result


@router.get("/{ticker}/news")
def get_stock_news(ticker: str):
    """Return news headlines with AI sentiment labels."""
    ticker = ticker.upper().strip()
    info = _get_stock_info(ticker)
    news_items = get_news(ticker)

    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if api_key and api_key != "placeholder":
        headlines_text = "\n".join(f"- {n['headline']}" for n in news_items)
        prompt = NEWS_SENTIMENT_PROMPT.format(ticker=ticker, headlines=headlines_text)
        raw = _call_claude(prompt)
        if raw:
            try:
                ai_news = json.loads(raw)
                for i, item in enumerate(ai_news[:len(news_items)]):
                    news_items[i]["sentiment"] = item.get("sentiment", news_items[i]["sentiment"])
                    news_items[i]["insight"] = item.get("insight", "")
            except Exception:
                news_items = get_mock_news_insights(news_items)
        else:
            news_items = get_mock_news_insights(news_items)
    else:
        news_items = get_mock_news_insights(news_items)

    return {"ticker": ticker, "company": info["company"], "news": news_items}


@router.get("/{ticker}/technicals")
def get_technical_indicators(ticker: str):
    """Return all technical indicator values for the indicators panel."""
    ticker = ticker.upper().strip()
    info = _get_stock_info(ticker)
    t = get_technicals(ticker)

    def trend(price, ma):
        if price > ma * 1.02:
            return "Above"
        if price < ma * 0.98:
            return "Below"
        return "At"

    price = t["current_price"]
    return {
        "ticker": ticker,
        "company": info["company"],
        # Core
        "rsi": t["rsi"],
        "rsi_signal": "Oversold" if t["rsi"] < 35 else ("Overbought" if t["rsi"] > 70 else "Neutral"),
        "macd_line": t["macd_line"],
        "macd_signal": t["macd_signal"],
        "macd_histogram": t["macd_histogram"],
        "macd_bias": "Bullish" if t["macd_line"] > t["macd_signal"] else "Bearish",
        "ma20": t["ma20"],
        "ma50": t["ma50"],
        "ma200": t["ma200"],
        "ma20_trend": trend(price, t["ma20"]),
        "ma50_trend": trend(price, t["ma50"]),
        "ma200_trend": trend(price, t["ma200"]),
        "volume": t["volume"],
        "avg_volume": t["avg_volume"],
        "volume_ratio": t["volume_ratio"],
        "volume_signal": "High" if t["volume_ratio"] > 1.5 else ("Low" if t["volume_ratio"] < 0.7 else "Normal"),
        "momentum_5d": t["momentum_5d"],
        "support_distance": t["support_distance"],
        # Bollinger Bands
        "bb_upper": t["bb_upper"],
        "bb_middle": t["bb_middle"],
        "bb_lower": t["bb_lower"],
        "bb_pct_b": t["bb_pct_b"],
        "bb_bandwidth": t["bb_bandwidth"],
        "bb_signal": "Near Upper" if t["bb_pct_b"] > 0.8 else ("Near Lower" if t["bb_pct_b"] < 0.2 else "Middle"),
        # ATR
        "atr": t["atr"],
        "atr_pct": round(t["atr"] / price * 100, 2),
        # ADX
        "adx": t["adx"],
        "adx_plus_di": t["adx_plus_di"],
        "adx_minus_di": t["adx_minus_di"],
        "adx_trend_strength": t["adx_trend_strength"],
        "adx_direction": "Bullish" if t["adx_plus_di"] > t["adx_minus_di"] else "Bearish",
        # Stochastic
        "stoch_k": t["stoch_k"],
        "stoch_d": t["stoch_d"],
        "stoch_signal": t["stoch_signal"],
        # OBV
        "obv_trend": t["obv_trend"],
        "obv_value": t["obv_value"],
        # Patterns
        "patterns": t["patterns"],
    }
