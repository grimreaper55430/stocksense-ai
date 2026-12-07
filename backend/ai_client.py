"""
Consolidated Claude call (audit finding M1) — every route that needs a JSON
response from Claude Haiku should go through call_claude_json() instead of
constructing its own anthropic.Anthropic() client and re-implementing
response parsing.
"""

import json
import os
import time

import anthropic

_MODEL = "claude-haiku-4-5-20251001"

_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

_client = None


def ai_enabled() -> bool:
    return bool(_API_KEY) and _API_KEY != "placeholder"


def _get_client():
    global _client
    if _client is not None:
        return _client
    if not ai_enabled():
        return None
    _client = anthropic.Anthropic(api_key=_API_KEY)
    return _client


def _extract_json(text: str):
    """First-{/[ to last-}/] extraction — sturdier than markdown-fence
    stripping against models that add stray commentary around the JSON."""
    starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not starts:
        return None
    start = min(starts)
    end = max(text.rfind("}"), text.rfind("]"))
    if end == -1 or end < start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except Exception as e:
        print(f"Claude JSON parse failed: {type(e).__name__}: {e} — raw text: {text!r}")
        return None


def call_claude_json(prompt: str, max_tokens: int = 1024, model: str = _MODEL):
    """Calls Claude Haiku with `prompt` and returns the parsed JSON object or
    array from the response. Returns None if AI is disabled, the call fails,
    or the response doesn't contain parseable JSON. Retries once after a 5s
    sleep on a 429 (Feature 4 runs up to 40 of these through 5 workers,
    which can brush per-minute limits on lower API tiers)."""
    client = _get_client()
    if not client:
        return None
    for attempt in (1, 2):
        try:
            message = client.messages.create(
                model=model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            text = message.content[0].text.strip()
            return _extract_json(text)
        except anthropic.RateLimitError as e:
            if attempt == 1:
                print("Claude API 429 — retrying once in 5s")
                time.sleep(5)
                continue
            print(f"Claude API error: {e}")
            return None
        except Exception as e:
            print(f"Claude API error: {type(e).__name__}: {e}")
            return None


def call_claude_text(prompt: str, max_tokens: int = 1024) -> str | None:
    """Calls Claude Haiku with `prompt` and returns the raw text response,
    unparsed — for prompts like STOCK_SNAPSHOT_PROMPT that return a plain
    paragraph rather than JSON. Returns None if AI is disabled or the call fails."""
    client = _get_client()
    if not client:
        return None
    try:
        message = client.messages.create(
            model=_MODEL,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text.strip()
    except Exception as e:
        print(f"Claude API error: {e}")
        return None
