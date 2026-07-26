"""Re-authorize Gmail with gmail.modify scope (required for inbox reading).

Run this script once from a terminal:
    python backend/employees/sdr_002/scripts/reauth_gmail.py

It will open a browser, ask you to sign in to Google, and print a new
GMAIL_REFRESH_TOKEN. Paste that value into your .env file.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# scripts/ -> sdr_002/ -> employees/ -> backend/ -> repo root
load_dotenv(Path(__file__).parent.parent.parent.parent.parent / ".env")

from google_auth_oauthlib.flow import InstalledAppFlow

CLIENT_ID     = os.environ["GMAIL_CLIENT_ID"]
CLIENT_SECRET = os.environ["GMAIL_CLIENT_SECRET"]

# gmail.modify covers: read + label + send (superset of gmail.send)
SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

client_config = {
    "installed": {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob", "http://localhost"],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}

flow = InstalledAppFlow.from_client_config(client_config, scopes=SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")

print("\n" + "="*60)
print("SUCCESS — New refresh token (gmail.modify scope):")
print("="*60)
print(f"\nGMAIL_REFRESH_TOKEN={creds.refresh_token}\n")
print("Paste this into your .env file, replacing the old value.")
print("="*60)
