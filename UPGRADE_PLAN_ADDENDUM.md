# UPGRADE_PLAN_ADDENDUM.md
## Corrections & amendments to UPGRADE_PLAN.md — July 5, 2026

**Save this file in the project root next to UPGRADE_PLAN.md.** Every Claude Code
kickoff prompt instructs reading both. Where this addendum conflicts with the
plan, **the addendum wins** — each item below was found by auditing the actual
backend source or by live-testing the external endpoints today.

---

### A1 — Two prompt names in the plan collide with existing constants ⚠️ (breaking)
Features 3 and 6 call for "NEW" `STOCK_ANALYSIS_PROMPT` and
`NEWS_SENTIMENT_PROMPT`. Both names **already exist** in `backend/prompts.py`
with different placeholder sets and live callers in `routes/analysis.py`.
Overwriting either silently breaks `/api/analysis/{ticker}` and
`/api/analysis/{ticker}/news` (their `.format()` calls KeyError into the mock
fallback with no visible error).

**Amendment:** the replacement `prompts.py` (already pasted before any feature
work) resolves this:
- Feature 3's snapshot prompt is **`STOCK_SNAPSHOT_PROMPT`** — use this name
  everywhere the plan says STOCK_ANALYSIS_PROMPT in Feature 3.
- Feature 6's batch news prompt is **`NEWS_IMPACT_PROMPT`** — use this name
  everywhere the plan says NEWS_SENTIMENT_PROMPT in Feature 6. Its contract is
  the plan's id-based one: input `{ticker}`, `{articles_json}`; output
  `[{"id","sentiment","reason"}]`.
- The two original constants keep their exact existing placeholders; do not
  modify their callers except as other addendum items direct.

### A2 — `schwab_client.py` already exists; "extract into" becomes "reuse" 
GG1 and Feature 2 describe creating `backend/schwab_client.py` "if it doesn't
exist." It exists, with `get_quote`, `get_quotes`, and `get_price_history`
already implemented. **Amendment:** no extraction/refactor step. Feature 1 does
NOT need to "add get_price_history" — it's there; `candles.py` calls
`get_price_history(symbol, interval="6M", aggregation="1D")` (the existing
period map resolves 6M → periodType=month, period=6, frequencyType=daily,
which is exactly the plan's request).

### A3 — Access-token expiry is the missing prerequisite (the plan only covers the refresh token)
The plan warns about the 7-day **refresh** token but not the ~30-minute
**access** token. The current client caches the access token for the process
lifetime (audit C2), so every feature's "live" path silently degrades to
mock/stale ~30 minutes after each `schwab_auth.py` run. **Amendment:** Feature 2
gains a step 0b: add `_refresh_access_token()` + a single 401-retry to
`schwab_client.py` (exact code in 01_CODE_AUDIT.md → C2), driven by new
`SCHWAB_APP_KEY` / `SCHWAB_APP_SECRET` env vars. `schwab_auth.py` stays frozen —
GG1 intact.

### A4 — Fix the quote price-preference order while in Feature 2
The plan's Feature 2 says "prefer lastPrice" but the current code prefers
`closePrice` (audit C3) — intraday prices are yesterday's close. Feature 2 must
flip the order in BOTH `get_quote` and `get_quotes`:
`lastPrice → mark → closePrice → extended.lastPrice → 0.0`.

### A5 — `.gitignore` BEFORE `git init`
The plan's "commit before Feature 2" instruction, run as written, commits
`schwab_tokens.json`, `backend/.env`, and the SQLite DB into git history.
**Amendment:** creating `.gitignore` (contents in audit H5) is the literal first
action of Feature 2, before `git init`.

### A6 — Feature 1 must also *wire* AI scoring, not just swap candle sources
The plan assumes "the existing per-stock Haiku scoring" works and Feature 1 just
feeds it real indicators. In reality `_ai_score()` is never called anywhere, and
its `.format()` call is missing seven placeholders so it would silently fail if
it were (audit C1). **Amendment to Feature 1 scope:** rewrite `_ai_score` to use
`prompts.render()` with the full field list, call it in the scan loop with the
mock score as the fallback rung, replace its bare `except:` with a logged
exception, and log `"AI scored N stocks"` per scan. Feature 4's funnel depends
on this actually existing.

### A7 — Real routes are `/api/scanner/run` etc., not `/api/scan`
GG5 and Feature 2 reference "/api/scan". The actual endpoints:
`GET /api/scanner/run`, `GET /api/scanner/manual/{ticker}`,
`GET /api/scanner/history`, and the scan code lives in
`backend/routes/scanner.py` (not main.py). All prompts below use the real paths;
GG5's additive-only rule applies to `/api/scanner/run`'s response items.

### A8 — Feature 2 may be partially done already: verify before building
Project history says real Schwab prices already flow through the scanner, which
implies quote calls live inside `mock_data.py` functions. **Amendment:** Feature
2 starts by reading `mock_data.get_all_stocks_summary` to find where
price/volume actually come from, prints one raw quote response (per the plan),
then only adds what's missing: the price-order fix (A4), real `gap_pct` from the
quote's `openPrice` vs `closePrice` (replacing manual_scan's RNG fake — audit
M5), the frontend Price column, and `data_source` groundwork.

### A9 — indicators.py return contract (small but load-bearing changes)
- `adx()` must return the tuple `(adx, plus_di, minus_di)` (or None) — the plan
  computes ±DI internally anyway, and the scanner prompt's trend group needs
  `+DI > -DI`.
- `compute_all_indicators` returns key **`momentum_5d`**, not the plan's
  `momentum_5d_pct` — every existing response field and prompt placeholder is
  already named `momentum_5d`; don't churn the name.
- The plan's conditional "update prompts.py if obv → obv_trend" is already
  satisfied: prompts already use `obv_trend`. No prompt edit needed for that.
- Also compute `relative_strength_5d = momentum_5d(stock) − momentum_5d(SPY)`
  from the candle cache (SPY is cached anyway for the regime feature) and a real
  `support_distance` from the 20-day low. Both replace fake values currently in
  the responses.

### A10 — All prompt formatting goes through `render()`
New wiring must call `render(PROMPT, **fields)` from `prompts.py` instead of
`PROMPT.format(**fields)`. It maps None→"n/a" and missing→"n/a", which is the
plan's "recent IPOs may return None → render as n/a, don't crash" requirement,
solved once for every feature. Switch `routes/analysis.py`'s
`STOCK_ANALYSIS_PROMPT.format(` to `render(STOCK_ANALYSIS_PROMPT,` during
Feature 1 (real data introduces the first None values).

### A11 — Threading rules for Feature 4 (and R3's fill job)
- Verify `database.py` creates the engine with
  `connect_args={"check_same_thread": False}` before adding any background
  thread.
- `warm_candle_cache` and the R3 fill job run in `threading.Thread(daemon=True)`
  and must build their **own** `SessionLocal()`; never touch a request's session.
- Stage B's `ThreadPoolExecutor(max_workers=5)` workers do the Anthropic calls
  ONLY and return plain dicts; all DB writes happen after the pool joins, on the
  request's session (avoids SQLite cross-thread writes entirely).
- Add a simple retry on Anthropic 429s (sleep 5s, retry once) — 40 Haiku calls
  through 5 workers can brush per-minute limits on lower API tiers.
- `uvicorn --reload` note: the reloader can double-fire startup work in dev;
  guard the warm thread with a module-level "already started" flag.

### A12 — Feature 4's universe build: iShares CSVs are dead too (verified today)
Live-tested July 5, 2026: the documented
`.../1467271812596.ajax?fileType=csv...` URLs for IVV/IJH/IJR now return an HTML
shell, not CSV (BlackRock moved the site to a JS app). **Amendment:** the
delivered `scripts/build_universe.py` tries iShares, sniffs the response, and
falls back to the Wikipedia component lists — which were tested end-to-end
today and produced a valid 450-symbol `universe.json` (already generated and
included; BRK/B and BF/B correctly in Schwab slash form). Because Wikipedia has
no index weights, selection uses a mega-cap seed + even-stride sampling, or
`--rank-by-volume` for a live Schwab dollar-volume ranking. The output contains
the plan's exact `as_of / count / symbols` keys plus additive metadata.

### A13 — Feature 4 must include the N+1 fix and GG10 wrapper
At 450 tickers the current one-SELECT-per-ticker ScanHistory upsert (audit M3)
and the missing per-symbol try/except (audit M4) stop being cosmetic. Both fixes
are in-scope for Feature 4 (funnel rewrite touches that loop anyway).

### A14 — Feature 6 details
- `get_open_trade_tickers()`: the schema check the plan asks for is done —
  `Trade.status == "open"` is correct; there are no null-exit-field semantics.
- `published_utc` parsing: use
  `datetime.fromisoformat(s.replace("Z", "+00:00"))` for safety across Python
  versions; store UTC, render local in the frontend.
- Sentiment goes through `NEWS_IMPACT_PROMPT` (A1) via one batched call per
  ticker; parse with the shared `call_claude_json` (first-`{`/`[` to last-`}`/`]`
  extraction — sturdier than the plan's fence-stripping).

### A15 — Recommendation R6: the watchlist table already exists
`models.py` already has `WatchlistItem` (`__tablename__ = "watchlist"`).
**Do not** create a second model with that table name — SQLAlchemy raises at
import. R6 is routes + frontend on the existing table; the optional `added_by`
column and its one-time `ALTER TABLE` are documented in models_additions.py.

### A16 — Consolidate the Claude call first touched by Feature 1
Three near-identical Claude-call/JSON-parse blocks exist (audit M1). Feature 1
creates `backend/ai_client.py` (`ai_enabled()`, `call_claude_json(prompt,
max_tokens)` — exact code in audit M1) and switches `routes/scanner.py` +
`routes/analysis.py` to it; `routes/journal.py` migrates during R2. This also
fixes the inconsistent `demo_mode` (audit M2).

### A17 — Position-sizing arithmetic is recomputed in Python
Wherever an AI response includes `shares` / `dollar_at_risk` / `risk_reward`
(Feature 3's snapshot deliberately has none; `/api/analysis` does), the backend
recomputes and overwrites them via `_sanitize_ai_analysis` (audit H4). Never
ship model arithmetic to a position-sizing UI.

### A18 — What the plan got right (no change; keep Claude Code from "improving" these)
Build order (price column → candles → search → universe → insider → news) is
correct and stays. GG2's fallback ladder, GG7 pacing numbers, the two-stage AI
funnel with `TOP_AI_CANDIDATES = 40`, the 6-months-of-candles-for-ADX-warmup
reasoning, epoch-**milliseconds** handling, symbol-in-params (never f-string
into the URL), Feature 5's P/S-codes-only rule, and Feature 6's 13-second
Polygon spacing are all verified sound. The Feature 5 redesign around Finnhub
Form 4 data is well-founded (Form 4 has a 2-business-day filing deadline vs. the
STOCK Act's 45-day allowance for congressional disclosures).
