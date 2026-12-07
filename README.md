# StockSense

A stock research app I built to find and plan swing trades. It scans about 450 stocks, ranks the best setups, and works out an entry, stop, target, and position size for each one I click on.

It's paper trading only. The app never places orders. I take the plans it makes and enter them on thinkorswim's paper account. It runs locally on my PC.

## What it does

- **Scanner.** Runs the whole stock universe through a two-stage funnel (details below) and shows the 20 best results, each with a 1 to 10 score and a label: Breakout, Momentum, Oversold, Watch, or Avoid.
- **Analysis.** Click a stock for a candlestick chart, a verdict, and a trade plan: entry, stop, target, share count, risk/reward, and a one-line reason. Position size is based on risking 1% of a $100k paper account.
- **Search.** Look up any ticker with a live Schwab quote.
- **Market regime banner.** Compares SPY to its 200-day average. Above it by more than 2% is bullish, below it by more than 2% is bearish, and anything in between is caution. In a bearish regime, scanner scores are capped at 6 out of 10.
- **Smart money badges.** Flags insider open-market buys and sells from SEC Form 4 filings, pulled through Finnhub.
- **News alerts.** Polygon news for the stocks I have open trades in, with the sentiment of each article classified once and cached.
- **Journal.** Log paper trades, close them out, see stats, and get feedback on each trade.
- **Score tracker.** Every scan score is saved. After 5 trading days the app records what the stock actually did, then groups scores into buckets so I can check whether higher scores really did better.
- **Watchlist.** Track stocks and add notes.

## How the scanner works

1. **Filter and rank the universe.** The universe is 450 tickers across the S&P 500, 400, and 600. Anything under $2 or under 300,000 shares of volume is dropped. The rest get a quick pre-score with no AI involved: 40% 5-day momentum, 30% how far RSI is from 50, and 30% volume compared to average.
2. **Score the top 40 with AI.** The 40 best pre-scores are sent to Claude Haiku along with their indicators, relative strength against SPY, the gap at the open, and the current market regime. Haiku gives each one a score and a label. The top 20 are shown.

This keeps AI calls to 40 per scan instead of 450. Indicators (RSI, stochastic, ADX, OBV, 5-day momentum, distance to 20-day support) are written in plain Python in `backend/indicators.py`.

Price history is cached daily so repeated scans don't hammer the API. If Schwab fails, it falls back to the last cached data, then to mock data, so the app still loads.

## Stack

- **Frontend:** React, Vite, Tailwind, TradingView Lightweight Charts, Recharts
- **Backend:** FastAPI, SQLAlchemy, SQLite
- **Data:** Schwab API (quotes and daily candles), Finnhub (insider trades), Polygon (news)
- **AI:** Claude Haiku 4.5 through the Anthropic API

## Running it

You need Python 3, Node.js, and API keys for the services above. Without keys the app still runs on mock data, so you can click around.

**Backend**

```
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Open `backend/.env` and add your keys: `ANTHROPIC_API_KEY`, `SCHWAB_APP_KEY`, `SCHWAB_APP_SECRET`, `FINNHUB_API_KEY`, `POLYGON_API_KEY`. Then log in to Schwab once, and start the server:

```
python schwab_auth.py
uvicorn main:app --reload --port 8000
```

**Frontend**

```
cd frontend
npm install
npm run dev
```

Then open http://localhost:5173. On Windows, `start.bat` does all of this in one go.

## Layout

```
backend/
  main.py            app setup and dashboard routes
  routes/            scanner, analysis, journal, watchlist, scores
  indicators.py      RSI, ADX, OBV, and the rest
  market_regime.py   SPY vs 200-day average
  smart_money.py     insider activity
  news.py            news alerts and sentiment
  score_tracker.py   checks scores against real results
  prompts.py         all AI prompts in one place
frontend/src/
  pages/             Dashboard, Scanner, Stock, Watchlist, Journal, ScoreTracker
  components/        charts, cards, trade modal, and so on
```

## Notes

This is a personal project for learning. It isn't financial advice, and the scores are an AI's opinion, not a prediction. The score tracker is there to check how good that opinion actually is. I used AI coding tools while building it.
