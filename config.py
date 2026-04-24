"""
config.py — Centralised configuration.
All values come from environment variables / .env file.
"""

import os
from typing import List

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── Telegram ────────────────────────────────────────────────────────────
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "").strip()

ADMIN_IDS: List[int] = [
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().lstrip("-").isdigit()
]

# ── SMM Panel ───────────────────────────────────────────────────────────
SMM_API_URL: str = "https://smmspeed.top/api/v2"   # locked — do not change
SMM_API_KEY: str = os.getenv("SMM_API_KEY", "").strip()

# ── Payment gateway ─────────────────────────────────────────────────────
PAYMENT_API_KEY:  str = "4EL8b5Yu5M9VM9nMt5GXNQ4gwKpQk8HX"
PAYMENT_BASE_URL: str = "https://payway.sktopupstore.com"

# ── Notification groups (Telegram group IDs) ────────────────────────────
DEPOSIT_GROUP_ID: str = os.getenv("DEPOSIT_GROUP_ID", "0").strip()
ORDER_GROUP_ID:   str = os.getenv("ORDER_GROUP_ID",   "0").strip()
TICKET_GROUP_ID:  str = os.getenv("TICKET_GROUP_ID",  "0").strip()

# ── Deeplink redirect proxy (optional) ─────────────────────────────────
# Set SERVER_URL=http://YOUR_IP:8080 in .env to hide payment gateway URLs
SERVER_URL:    str = os.getenv("SERVER_URL", "").rstrip("/")
REDIRECT_PORT: int = int(os.getenv("REDIRECT_PORT", "8080"))

# ── SQLite database path ────────────────────────────────────────────────
DB_PATH: str = "smm_bot.db"

# ── Validation ──────────────────────────────────────────────────────────
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is required — set it in .env")
