"""
build_universe.py — one-time (rerun quarterly) generator for backend/data/universe.json

Builds a 300-500 ticker universe covering the S&P 500 (large cap), S&P MidCap 400,
and S&P SmallCap 600, in Schwab symbol format (class shares use "/", e.g. BRK/B).

Run from the project root:
    python scripts\build_universe.py
Optional (requires a valid schwab_tokens.json — ranks each index's candidates by
real dollar volume instead of the offline heuristic):
    python scripts\build_universe.py --rank-by-volume

Source strategy (verified July 5, 2026):
  1. iShares holdings CSVs (IVV / IJH / IJR). NOTE: as of July 2026 the documented
     ".ajax?fileType=csv" download URLs return an HTML shell instead of CSV — the
     script still tries them first (cheap, and they may come back), sniffs the
     response, and moves on if it isn't real CSV.
  2. Wikipedia component lists (List of S&P 500/400/600 companies) — the reliable
     path today. Wikipedia gives membership but not index weights, so:
       - S&P 500 slice: a seed list of ~30 mega caps is always included, then the
         rest of the slot is filled by even-stride sampling across the alphabetized
         list (keeps sector diversity without weight data).
       - MidCap/SmallCap slices: even-stride sampling (these indexes are much
         flatter, so sampling loses little).
     With --rank-by-volume, each index's full candidate list is ranked by
     lastPrice * totalVolume from a live Schwab batch quote instead — the best
     liquidity proxy for a scanner.

Output format (exactly what universe.py expects, plus extra metadata fields):
    {"as_of": "YYYY-MM-DD", "count": N, "symbols": [...],
     "index_counts": {...}, "source": "..."}
"""

import argparse
import csv
import io
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests

# ------------------------------------------------------------------ config ---

PER_INDEX = 150          # target symbols taken from each of the three indexes
MAX_SYMBOL_LEN = 7       # anything longer is junk (units, warrants, etc.)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
OUT_PATH = BACKEND_DIR / "data" / "universe.json"

HEADERS = {"User-Agent": "Mozilla/5.0 (StockSense AI universe builder; educational project)"}

ISHARES = {
    # etf: (product_id, slug)
    "IVV": ("239726", "ishares-core-sp-500-etf"),
    "IJH": ("239763", "ishares-core-sp-mid-cap-etf"),
    "IJR": ("239774", "ishares-core-sp-small-cap-etf"),
}

WIKIPEDIA = {
    "IVV": "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
    "IJH": "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
    "IJR": "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies",
}

INDEX_LABEL = {"IVV": "S&P 500", "IJH": "S&P MidCap 400", "IJR": "S&P SmallCap 600"}

# Mega caps guaranteed into the S&P 500 slice when we have no weight data.
# (Roughly the top of the index by weight; exact order doesn't matter.)
CORE_SEED = [
    "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "GOOG", "AVGO", "TSLA",
    "BRK/B", "LLY", "JPM", "V", "UNH", "XOM", "MA", "COST", "HD", "PG",
    "NFLX", "JNJ", "ABBV", "BAC", "CRM", "WMT", "KO", "ORCL", "CVX", "AMD",
    "MRK", "PEP", "ADBE",
]


# ------------------------------------------------------------------ helpers ---

def clean_symbol(raw: str) -> str | None:
    """Uppercase, strip, convert class-share dots to Schwab slashes, reject junk."""
    s = (raw or "").strip().upper()
    if not s or len(s) > MAX_SYMBOL_LEN:
        return None
    if any(ch.isdigit() for ch in s):          # cash rows, futures, some prefs
        return None
    s = s.replace(".", "/").replace("-", "/")  # BRK.B / BRK-B -> BRK/B
    if not re.fullmatch(r"[A-Z]{1,5}(/[A-Z]{1,2})?", s):
        return None
    return s


def stride_sample(items: list[str], n: int) -> list[str]:
    """Evenly-spaced sample of n items from an ordered list (keeps diversity)."""
    if len(items) <= n:
        return list(items)
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


# ------------------------------------------------------- source 1: iShares ---

def fetch_ishares(etf: str) -> list[tuple[str, float]] | None:
    """
    Try the legacy holdings-CSV download. Returns [(symbol, weight_pct), ...]
    sorted by weight desc, or None if the endpoint no longer serves CSV.
    """
    pid, slug = ISHARES[etf]
    url = (f"https://www.ishares.com/us/products/{pid}/{slug}/"
           f"1467271812596.ajax?fileType=csv&fileName={etf}_holdings&dataType=fund")
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
    except Exception as e:
        print(f"  [iShares {etf}] request failed: {e}")
        return None
    body = r.text
    if r.status_code != 200 or "<html" in body[:300].lower():
        print(f"  [iShares {etf}] no CSV at documented URL (status {r.status_code}) — falling back")
        return None

    # The real CSV has ~9 metadata lines before the header row that contains "Ticker".
    lines = body.splitlines()
    header_i = next((i for i, ln in enumerate(lines[:30]) if "Ticker" in ln), None)
    if header_i is None:
        print(f"  [iShares {etf}] response was not a holdings CSV — falling back")
        return None

    rows = list(csv.DictReader(io.StringIO("\n".join(lines[header_i:]))))
    out = []
    for row in rows:
        if row.get("Asset Class") and row["Asset Class"].strip() != "Equity":
            continue
        sym = clean_symbol(row.get("Ticker", ""))
        if not sym:
            continue
        try:
            weight = float(str(row.get("Weight (%)", "0")).replace(",", ""))
        except ValueError:
            weight = 0.0
        out.append((sym, weight))
    out.sort(key=lambda t: t[1], reverse=True)
    print(f"  [iShares {etf}] parsed {len(out)} equity holdings")
    return out or None


# ---------------------------------------------------- source 2: Wikipedia ---

def fetch_wikipedia(etf: str) -> list[str] | None:
    """Parse the constituents table of the matching Wikipedia list page."""
    url = WIKIPEDIA[etf]
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
    except Exception as e:
        print(f"  [Wikipedia {etf}] request failed: {e}")
        return None
    html = r.text

    anchor = html.find('id="constituents"')
    if anchor == -1:
        anchor = html.find("<table")          # fall back to first table
    end = html.find("</table>", anchor)
    segment = html[anchor:end if end != -1 else None]

    # Each data row's first cell is the ticker, wrapped in an exchange link:
    # <tr ...> <td ...><a ...>MMM</a></td> ...
    # First cell of each data row; tolerate trailing comments/whitespace after the
    # symbol (e.g. Wikipedia's BRK.B cell contains an HTML comment before </td>).
    raw = re.findall(
        r"<tr[^>]*>\s*<td[^>]*>\s*(?:<a[^>]*>)?([A-Z][A-Z.\-]{0,6})\b",
        segment,
    )
    symbols, seen = [], set()
    for token in raw:
        sym = clean_symbol(token)
        if sym and sym not in seen:
            seen.add(sym)
            symbols.append(sym)
    print(f"  [Wikipedia {etf}] parsed {len(symbols)} constituents")
    return symbols or None


# --------------------------------------------- optional: Schwab volume rank ---

def rank_by_dollar_volume(candidates: list[str]) -> list[str] | None:
    """
    Rank candidates by lastPrice * totalVolume using the app's own Schwab client.
    Returns the ranked list, or None if Schwab isn't available (no tokens, etc.).
    """
    sys.path.insert(0, str(BACKEND_DIR))
    try:
        from schwab_client import get_quotes  # noqa: E402
    except Exception as e:
        print(f"  [rank] could not import backend schwab_client: {e}")
        return None

    scores: dict[str, float] = {}
    for i in range(0, len(candidates), 100):           # Schwab batch limit
        chunk = candidates[i:i + 100]
        quotes = get_quotes(chunk)
        if quotes is None:
            print("  [rank] Schwab quotes unavailable — using offline heuristic instead")
            return None
        for sym, q in quotes.items():
            scores[sym] = float(q.get("price") or 0) * float(q.get("volume") or 0)
        time.sleep(0.6)                                # stay well under rate limits
    ranked = sorted((s for s in candidates if s in scores), key=lambda s: scores[s], reverse=True)
    print(f"  [rank] ranked {len(ranked)} symbols by dollar volume")
    return ranked or None


# --------------------------------------------------------------- selection ---

def select_for_index(etf: str, rank_by_volume: bool, n: int) -> list[str]:
    """Return up to n symbols for one index, best sources first."""
    # 1) iShares (has weights) — currently expected to fail, kept for the future.
    weighted = fetch_ishares(etf)
    if weighted:
        return [sym for sym, _ in weighted[:n]]

    # 2) Wikipedia membership list.
    members = fetch_wikipedia(etf)
    if not members:
        print(f"  [{etf}] ERROR: no source worked — this index will be missing.")
        return []

    # 2a) Optional live liquidity ranking.
    if rank_by_volume:
        ranked = rank_by_dollar_volume(members)
        if ranked:
            return ranked[:n]

    # 2b) Offline heuristic: seed mega caps (S&P 500 only), then stride-sample.
    members_sorted = sorted(members)
    if etf == "IVV":
        seed = [s for s in CORE_SEED if s in set(members_sorted)]
        remainder = [s for s in members_sorted if s not in set(seed)]
        return seed + stride_sample(remainder, n - len(seed))
    return stride_sample(members_sorted, n)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build backend/data/universe.json")
    parser.add_argument("--rank-by-volume", action="store_true",
                        help="Rank each index by live Schwab dollar volume (needs valid tokens)")
    parser.add_argument("--per-index", type=int, default=PER_INDEX,
                        help=f"Symbols per index (default {PER_INDEX})")
    args = parser.parse_args()
    n = args.per_index

    print(f"Building universe ({n} per index) ...")
    universe: list[str] = []
    seen: set[str] = set()
    index_counts: dict[str, int] = {}

    for etf in ("IVV", "IJH", "IJR"):
        print(f"\n{INDEX_LABEL[etf]} ({etf}):")
        picked = select_for_index(etf, args.rank_by_volume, n)
        added = 0
        for sym in picked:                     # dedupe across indexes
            if sym not in seen:
                seen.add(sym)
                universe.append(sym)
                added += 1
        index_counts[INDEX_LABEL[etf]] = added
        print(f"  -> added {added} (universe now {len(universe)})")

    if len(universe) < 100:
        print("\nFATAL: fewer than 100 symbols collected — refusing to write a bad universe.json.")
        print("Check your internet connection, or paste index lists manually into the JSON.")
        return 1

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "as_of": date.today().isoformat(),
        "count": len(universe),
        "symbols": universe,
        "index_counts": index_counts,
        "source": "wikipedia+seed" if not args.rank_by_volume else "wikipedia+schwab_volume",
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2))

    small_caps = [s for s in universe if s in set(universe[-index_counts.get('S&P SmallCap 600', 0):])][:8]
    print("\n" + "=" * 60)
    print(f"Wrote {OUT_PATH}")
    print(f"  as_of:  {payload['as_of']}")
    print(f"  count:  {payload['count']}")
    for label, n in index_counts.items():
        print(f"  {label}: {n}")
    print(f"  sample small caps: {', '.join(small_caps)}")
    print(f"  class-share symbols: {', '.join(s for s in universe if '/' in s) or '(none)'}")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
