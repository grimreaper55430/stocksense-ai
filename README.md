# StockSense AI

A full-stack AI-powered stock research application for paper trading practice on thinkorswim.

**Tech stack:** React + Tailwind CSS · Python FastAPI · Google Gemini 2.5 Pro · TradingView Lightweight Charts · SQLite

---

## Quick Start

### 1. Backend

```bash
cd backend

# Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment variables
copy .env.example .env         # Windows
# cp .env.example .env         # macOS / Linux
# (optional) Add your GEMINI_API_KEY to .env

# Start the backend server
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`.  
Interactive API docs: `http://localhost:8000/docs`

### 2. Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start the development server
npm run dev
```

Open `http://localhost:5173` in your browser.

> **Note:** The app works fully without any API key. It runs in "demo mode" with mock data and pre-generated AI-style responses. A yellow banner in the app will notify you when you're in demo mode.

---

## Features

| Page | What it does |
|------|-------------|
| **Dashboard** | Live market overview (S&P 500, NASDAQ, DOW), AI top picks, open trades, portfolio summary |
| **Scanner** | Scores 50 stocks 1–10, manual ticker input, filter by sector/signal/score |
| **Analysis** | Candlestick chart, AI verdict (BUY/AVOID/WATCH), entry/stop/target, position sizing, news feed |
| **Watchlist** | Track stocks, re-run analysis, add notes |
| **Journal** | Log paper trades, close them, view stats, get AI coaching feedback per trade |

---

## When You're Ready for Real Data

All mock data is isolated in `backend/mock_data.py`. Every function that simulates an API call is labeled with:

```python
# SWAP: Replace with Schwab API call here when ready
```

### Step 1 — Wire up Schwab API

Replace each function body in `mock_data.py` with the equivalent Schwab API call:

| Function | Schwab endpoint to call |
|----------|------------------------|
| `get_ohlcv_data(ticker, days)` | `GET /marketdata/v1/pricehistory` |
| `get_technicals(ticker)` | Derived from pricehistory |
| `get_news(ticker)` | `GET /marketdata/v1/movers` or partner news feed |
| `get_market_overview()` | `GET /marketdata/v1/quotes` for index ETFs |
| `get_all_stocks_summary()` | Batch quote request |

Schwab Python SDK: `pip install schwab-py`

### Step 2 — Switch from Gemini to Claude (optional)

All Gemini calls are labeled:

```python
# SWAP: Replace with Anthropic Claude API here when ready
```

To switch to Claude, change 3 lines in each route file:

```python
# Before (Gemini):
import google.generativeai as genai
genai.configure(api_key=api_key)
model = genai.GenerativeModel("gemini-2.5-pro")
response = model.generate_content(prompt)
text = response.text

# After (Claude):
import anthropic
client = anthropic.Anthropic(api_key=api_key)
message = client.messages.create(
    model="claude-opus-4-8",
    max_tokens=1024,
    messages=[{"role": "user", "content": prompt}]
)
text = message.content[0].text
```

Then `pip install anthropic` and set `ANTHROPIC_API_KEY` in your `.env`.

---

## Risk Management Rules

These are baked into every AI prompt and cannot be overridden by the AI:

- **1% account risk** per trade (based on $100,000 paper account)
- **Minimum 2:1 risk/reward ratio** before BUY is recommended
- Never recommend stocks with earnings within 5 days
- Never recommend stocks with avg daily volume under 500,000
- High-volatility stocks (beta > 1.5) always get a risk warning

---

## Project Structure

```
stocksense-ai/
├── backend/
│   ├── main.py           # FastAPI app, startup, dashboard endpoints
│   ├── mock_data.py      # All mock data — swap to Schwab API here
│   ├── prompts.py        # All AI prompts — edit to tune AI behavior
│   ├── database.py       # SQLite + SQLAlchemy setup
│   ├── models.py         # Database table definitions
│   ├── stocksense.db     # Auto-created on first run
│   └── routes/
│       ├── scanner.py    # /api/scanner/*
│       ├── analysis.py   # /api/analysis/*
│       ├── watchlist.py  # /api/watchlist/*
│       └── journal.py    # /api/journal/*
└── frontend/
    └── src/
        ├── pages/        # Dashboard, Scanner, Analysis, Watchlist, Journal
        ├── components/   # Navbar, Chart, AIPanel, StockCard, TradeModal
        └── utils/api.js  # Axios instance
```

---

## Database

SQLite file is auto-created at `backend/stocksense.db` on first run.

| Table | Stores |
|-------|--------|
| `watchlist` | ticker, company, date_added, notes, ai_score |
| `trades` | entry, stop, target, shares, status, P&L, AI feedback |
| `scan_history` | ticker, score, signal, timestamp |
