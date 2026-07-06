r"""
Smoke test — Schwab /pricehistory endpoint (Feature 1 prerequisite).

Run from the PROJECT ROOT:
    python backend\smoke_pricehistory.py

Reuses the app's own Schwab client (schwab_client._get_client), which loads
schwab_tokens.json exactly the way the running app does — no hand-parsing.

Expected output:
    status: 200 | empty: False | candles: ~126
    last candle: <the most recent trading day>

If you see 401: your access token is expired (they only live ~30 minutes).
Re-run schwab_auth.py, or rely on the auto-refresh added in Feature 2.
"""

import sys
from datetime import datetime
from pathlib import Path

# Make `import schwab_client` work whether run from the project root or backend/
sys.path.insert(0, str(Path(__file__).resolve().parent))

from schwab_client import _get_client  # noqa: E402 — intentionally reusing app internals


def main() -> int:
    client = _get_client()
    if client is None:
        print("FAIL: no Schwab client — schwab_tokens.json missing or unreadable.")
        print("Run: python schwab_auth.py")
        return 1

    r = client.price_history(
        "AAPL",
        periodType="month",
        period=6,
        frequencyType="daily",
        frequency=1,
        needExtendedHoursData=False,
    )
    print(f"status: {r.status_code}")
    if r.status_code == 401:
        print("FAIL: 401 Unauthorized — access token expired (~30 min lifetime).")
        print("Re-run schwab_auth.py and try again.")
        return 1
    if r.status_code != 200:
        print(f"FAIL: unexpected status. Body starts: {r.text[:300]}")
        return 1

    data = r.json()
    candles = data.get("candles", [])
    print(f"empty: {data.get('empty')} | candles: {len(candles)}")
    if not candles:
        print("FAIL: 200 but no candles — check the symbol/params.")
        return 1

    last = candles[-1]
    last_date = datetime.fromtimestamp(last["datetime"] / 1000).strftime("%Y-%m-%d")
    print(f"last candle: {last_date}  O={last['open']} H={last['high']} "
          f"L={last['low']} C={last['close']} V={last['volume']}")
    print("PASS" if len(candles) >= 100 else
          f"WARN: only {len(candles)} candles (expected ~126 for 6 months)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
