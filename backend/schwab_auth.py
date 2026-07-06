"""
One-time Schwab OAuth login.

Run this script directly (`python schwab_auth.py`) whenever you need to
(re)authenticate with Schwab. It walks you through the browser login flow
and saves the resulting access/refresh tokens to schwab_tokens.json so the
main app can read them without prompting for input.
"""

import base64
import json
import os
import urllib.parse
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

_AUTH_URL = "https://api.schwabapi.com/v1/oauth/authorize"
_TOKEN_URL = "https://api.schwabapi.com/v1/oauth/token"
_REDIRECT_URI = "https://127.0.0.1:5173"
_TOKENS_PATH = Path(__file__).parent / "schwab_tokens.json"


def main():
    app_key = os.getenv("SCHWAB_APP_KEY", "")
    app_secret = os.getenv("SCHWAB_APP_SECRET", "")
    if not app_key or not app_secret or app_key == "placeholder" or app_secret == "placeholder":
        print("SCHWAB_APP_KEY / SCHWAB_APP_SECRET are not set in .env")
        return

    auth_url = f"{_AUTH_URL}?client_id={app_key}&redirect_uri={_REDIRECT_URI}"
    print("Open this URL in your browser to log in and authorize Schwab access:")
    print(auth_url)
    redirect_response = input(
        "After logging in, you'll be redirected to a https://127.0.0.1:5173/?code=... URL. "
        "Paste the full redirect URL here: "
    ).strip()

    parsed = urllib.parse.urlparse(redirect_response)
    code = urllib.parse.parse_qs(parsed.query).get("code", [None])[0]
    if not code:
        print("Authentication failed: no authorization code found in redirect URL")
        return

    credentials = base64.b64encode(f"{app_key}:{app_secret}".encode()).decode()

    token_response = requests.post(
        _TOKEN_URL,
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": _REDIRECT_URI,
        },
    )
    token_response.raise_for_status()
    token_data = token_response.json()

    access_token = token_data.get("access_token")
    refresh_token = token_data.get("refresh_token")
    if not access_token or not refresh_token:
        print("Authentication failed: token response did not include access_token/refresh_token")
        return

    _TOKENS_PATH.write_text(json.dumps({
        "access_token": access_token,
        "refresh_token": refresh_token,
    }, indent=2))

    print(f"Success! Tokens saved to {_TOKENS_PATH}")


if __name__ == "__main__":
    main()
