"""
SMM Speed Panel Bot — Complete Rewrite
Payment: payway.sktopupstore.com  |  API Key: 4EL8b5Yu5M9VM9nMt5GXNQ4gwKpQk8HX
"""

import hashlib
import html
import logging
import os
import re
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from typing import Dict, List, Optional, Tuple

import qrcode
import requests
from telebot import TeleBot
from telebot.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════
#  CONFIG
# ═══════════════════════════════════════════════════════════════════════

BOT_TOKEN        = os.getenv("BOT_TOKEN", "").strip()
PAYMENT_API_KEY  = "4EL8b5Yu5M9VM9nMt5GXNQ4gwKpQk8HX"
PAYMENT_BASE_URL = "https://payway.sktopupstore.com"
SMM_API_URL      = "https://smmspeed.top/api/v2"
SMM_API_KEY      = os.getenv("SMM_API_KEY", "").strip()

# Combo services: require 2 provider IDs (Like ID + View ID)
COMBO_SERVICES   = {"tiktok_likes_views"}
# For each combo: views_qty / ratio = likes_qty
COMBO_LIKE_RATIO = {"tiktok_likes_views": 10}

# Optional redirect proxy — hides the real deeplink URL from users
# Set SERVER_URL=http://YOUR_SERVER_IP:8080 in .env to enable
SERVER_URL    = os.getenv("SERVER_URL", "").rstrip("/")
REDIRECT_PORT = int(os.getenv("REDIRECT_PORT", "8080"))

ADMIN_IDS: List[int] = [
    int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().lstrip("-").isdigit()
]
_ENV_DEP_GID = os.getenv("DEPOSIT_GROUP_ID", "0").strip()
_ENV_ORD_GID = os.getenv("ORDER_GROUP_ID",  "0").strip()
_ENV_TKT_GID = os.getenv("TICKET_GROUP_ID", "0").strip()

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is required")

bot = TeleBot(BOT_TOKEN, parse_mode=None)

# ═══════════════════════════════════════════════════════════════════════
#  PLATFORMS & DEFAULT PACKAGES
#
#  Service flags:
#    need_link      — requires a post/video URL
#    need_username  — requires a username  (TikTok Comments needs both)
#    need_comment   — requires comment text
#    multi_comment  — multi-line comments one-per-line  (FB Comments)
#    reaction_types — non-empty → show reaction picker BEFORE packages
#
#  Package tuple: (quantity, price_usd, display_label)
# ═══════════════════════════════════════════════════════════════════════

PLATFORMS: Dict[str, Dict] = {
    "tiktok": {
        "name": "🎵 TikTok", "emoji": "🎵",
        "services": {
            "tiktok_likes_kh": {
                "name": "🇰🇭 TikTok Likes ខ្មែរ",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (300,  1.00, "300–1K Likes + 1.3K Views"),
                    (1000, 2.00, "1K–4K Likes + 2.6K Views"),
                ],
            },
            "tiktok_likes": {
                "name": "💖 TikTok Likes",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.03, "100 Likes"),
                    (200,   0.07, "200 Likes"),
                    (500,   0.17, "500 Likes"),
                    (1000,  0.35, "1K Likes"),
                    (2000,  0.70, "2K Likes"),
                    (5000,  1.75, "5K Likes"),
                    (10000, 3.50, "10K Likes"),
                    (20000, 7.00, "20K Likes"),
                ],
            },
            "tiktok_likes_views": {
                "name": "❤️ TikTok Likes + Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,   0.25,  "1K Views + 100 Likes"),
                    (2000,   0.50,  "2K Views + 200 Likes"),
                    (5000,   1.20,  "5K Views + 500 Likes"),
                    (10000,  2.30,  "10K Views + 1K Likes"),
                    (20000,  4.50,  "20K Views + 2K Likes"),
                    (50000,  11.00, "50K Views + 5K Likes"),
                    (100000, 22.00, "100K Views + 10K Likes"),
                    (200000, 44.00, "200K Views + 20K Likes"),
                    (500000, 110.00,"500K Views + 50K Likes"),
                ],
            },
            "tiktok_views": {
                "name": "👀 TikTok Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,    0.20,  "1K Views"),
                    (2000,    0.40,  "2K Views"),
                    (5000,    1.00,  "5K Views"),
                    (10000,   2.00,  "10K Views"),
                    (20000,   4.00,  "20K Views"),
                    (50000,   10.00, "50K Views"),
                    (100000,  20.00, "100K Views"),
                    (200000,  40.00, "200K Views"),
                    (500000,  100.00,"500K Views"),
                    (1000000, 200.00,"1M Views"),
                ],
            },
            "tiktok_saves": {
                "name": "🔖 TikTok Saves",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.50,  "100 Saves"),
                    (200,   1.00,  "200 Saves"),
                    (500,   2.50,  "500 Saves"),
                    (1000,  5.00,  "1K Saves"),
                    (2000,  10.00, "2K Saves"),
                    (5000,  25.00, "5K Saves"),
                    (10000, 50.00, "10K Saves"),
                ],
            },
            "tiktok_shares": {
                "name": "🔄 TikTok Shares",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.60,  "100 Shares"),
                    (200,   1.20,  "200 Shares"),
                    (500,   3.00,  "500 Shares"),
                    (1000,  6.00,  "1K Shares"),
                    (2000,  12.00, "2K Shares"),
                    (5000,  30.00, "5K Shares"),
                    (10000, 60.00, "10K Shares"),
                ],
            },
            "tiktok_followers": {
                "name": "👥 TikTok Followers",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.80,  "100 Followers"),
                    (200,   1.60,  "200 Followers"),
                    (500,   4.00,  "500 Followers"),
                    (1000,  8.00,  "1K Followers"),
                    (2000,  16.00, "2K Followers"),
                    (5000,  40.00, "5K Followers"),
                    (10000, 80.00, "10K Followers"),
                ],
            },
            "tiktok_story_likes": {
                "name": "📲 TikTok Story Likes",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.40,  "100 Likes"),
                    (200,  0.80,  "200 Likes"),
                    (500,  2.00,  "500 Likes"),
                    (1000, 4.00,  "1K Likes"),
                    (2000, 8.00,  "2K Likes"),
                    (5000, 20.00, "5K Likes"),
                ],
            },
            "tiktok_comments": {
                "name": "💬 TikTok Comments",
                # Needs BOTH link (video URL) AND username
                "need_link": True, "need_username": True,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (10,  0.50,  "10 Comments"),
                    (20,  1.00,  "20 Comments"),
                    (50,  2.50,  "50 Comments"),
                    (100, 5.00,  "100 Comments"),
                    (200, 10.00, "200 Comments"),
                    (500, 25.00, "500 Comments"),
                ],
            },
        },
    },
    "facebook": {
        "name": "📘 Facebook", "emoji": "📘",
        "services": {
            "fb_page_followers": {
                "name": "📄 FB Page Followers",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.50,  "100 Followers"),
                    (500,   2.50,  "500 Followers"),
                    (1000,  5.00,  "1K Followers"),
                    (5000,  25.00, "5K Followers"),
                    (10000, 50.00, "10K Followers"),
                ],
            },
            "fb_profile_followers": {
                "name": "👤 FB Profile Followers",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.50, "100 Followers"),
                    (500,  2.50, "500 Followers"),
                    (1000, 5.00, "1K Followers"),
                ],
            },
            "fb_story_reactions_like":  {"name": "👍 Story Like Reactions",  "need_link": True, "need_username": False, "need_comment": False, "multi_comment": False, "reaction_types": [], "packages": [(100, 0.30, "100 Reactions"), (500, 1.50, "500 Reactions"), (1000, 3.00, "1K Reactions")]},
            "fb_story_reactions_love":  {"name": "🥰 Story Love Reactions",  "need_link": True, "need_username": False, "need_comment": False, "multi_comment": False, "reaction_types": [], "packages": [(100, 0.30, "100 Reactions"), (500, 1.50, "500 Reactions"), (1000, 3.00, "1K Reactions")]},
            "fb_story_reactions_haha":  {"name": "😂 Story Haha Reactions",  "need_link": True, "need_username": False, "need_comment": False, "multi_comment": False, "reaction_types": [], "packages": [(100, 0.30, "100 Reactions"), (500, 1.50, "500 Reactions"), (1000, 3.00, "1K Reactions")]},
            "fb_story_reactions_care":  {"name": "🤗 Story Care Reactions",  "need_link": True, "need_username": False, "need_comment": False, "multi_comment": False, "reaction_types": [], "packages": [(100, 0.30, "100 Reactions"), (500, 1.50, "500 Reactions"), (1000, 3.00, "1K Reactions")]},
            "fb_story_reactions_sad":   {"name": "😢 Story Sad Reactions",   "need_link": True, "need_username": False, "need_comment": False, "multi_comment": False, "reaction_types": [], "packages": [(100, 0.30, "100 Reactions"), (500, 1.50, "500 Reactions"), (1000, 3.00, "1K Reactions")]},
            "fb_story_reactions_wow":   {"name": "😮 Story Wow Reactions",   "need_link": True, "need_username": False, "need_comment": False, "multi_comment": False, "reaction_types": [], "packages": [(100, 0.30, "100 Reactions"), (500, 1.50, "500 Reactions"), (1000, 3.00, "1K Reactions")]},
            "fb_story_reactions_angry": {"name": "😡 Story Angry Reactions", "need_link": True, "need_username": False, "need_comment": False, "multi_comment": False, "reaction_types": [], "packages": [(100, 0.30, "100 Reactions"), (500, 1.50, "500 Reactions"), (1000, 3.00, "1K Reactions")]},
            "fb_shares": {
                "name": "🔁 FB Shares",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (10,  0.50,  "10 Shares"),
                    (50,  2.50,  "50 Shares"),
                    (100, 5.00,  "100 Shares"),
                    (500, 25.00, "500 Shares"),
                ],
            },
            "fb_live_views": {
                "name": "📡 FB Live Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30,  "100 Views"),
                    (500,  1.50,  "500 Views"),
                    (1000, 3.00,  "1K Views"),
                    (5000, 15.00, "5K Views"),
                ],
            },
            "fb_story_views": {
                "name": "📖 FB Story Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.20,  "100 Views"),
                    (500,  1.00,  "500 Views"),
                    (1000, 2.00,  "1K Views"),
                    (5000, 10.00, "5K Views"),
                ],
            },
            "fb_video_views": {
                "name": "🎬 FB Video Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,  0.50,  "1K Views"),
                    (5000,  2.50,  "5K Views"),
                    (10000, 5.00,  "10K Views"),
                    (50000, 25.00, "50K Views"),
                ],
            },
            "fb_reactions_like": {
                "name": "👍 FB Like Reactions",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30,  "100 Reactions"),
                    (500,  1.50,  "500 Reactions"),
                    (1000, 3.00,  "1K Reactions"),
                    (5000, 15.00, "5K Reactions"),
                ],
            },
            "fb_reactions_love": {
                "name": "🥰 FB Love Reactions",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30,  "100 Reactions"),
                    (500,  1.50,  "500 Reactions"),
                    (1000, 3.00,  "1K Reactions"),
                    (5000, 15.00, "5K Reactions"),
                ],
            },
            "fb_reactions_haha": {
                "name": "😂 FB Haha Reactions",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30,  "100 Reactions"),
                    (500,  1.50,  "500 Reactions"),
                    (1000, 3.00,  "1K Reactions"),
                    (5000, 15.00, "5K Reactions"),
                ],
            },
            "fb_reactions_care": {
                "name": "🤗 FB Care Reactions",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30,  "100 Reactions"),
                    (500,  1.50,  "500 Reactions"),
                    (1000, 3.00,  "1K Reactions"),
                    (5000, 15.00, "5K Reactions"),
                ],
            },
            "fb_reactions_sad": {
                "name": "😢 FB Sad Reactions",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30,  "100 Reactions"),
                    (500,  1.50,  "500 Reactions"),
                    (1000, 3.00,  "1K Reactions"),
                    (5000, 15.00, "5K Reactions"),
                ],
            },
            "fb_reactions_wow": {
                "name": "😮 FB Wow Reactions",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30,  "100 Reactions"),
                    (500,  1.50,  "500 Reactions"),
                    (1000, 3.00,  "1K Reactions"),
                    (5000, 15.00, "5K Reactions"),
                ],
            },
            "fb_reactions_angry": {
                "name": "😡 FB Angry Reactions",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30,  "100 Reactions"),
                    (500,  1.50,  "500 Reactions"),
                    (1000, 3.00,  "1K Reactions"),
                    (5000, 15.00, "5K Reactions"),
                ],
            },
            "fb_comments": {
                "name": "💬 FB Comments",
                # Multi-line: each line = one comment
                "need_link": True, "need_username": False,
                "need_comment": True, "multi_comment": True,
                "reaction_types": [],
                "packages": [
                    (10,  0.50,  "10 Comments"),
                    (50,  2.50,  "50 Comments"),
                    (100, 5.00,  "100 Comments"),
                    (500, 25.00, "500 Comments"),
                ],
            },
        },
    },
    "telegram": {
        "name": "✈️ Telegram", "emoji": "✈️",
        "services": {
            "tg_members": {
                "name": "👥 TG Members",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  1.00,  "100 Members"),
                    (500,  5.00,  "500 Members"),
                    (1000, 10.00, "1K Members"),
                    (5000, 50.00, "5K Members"),
                ],
            },
            "tg_views": {
                "name": "👁️ TG Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,  0.50, "1K Views"),
                    (5000,  2.50, "5K Views"),
                    (10000, 5.00, "10K Views"),
                ],
            },
            "tg_mix_positive": {
                "name": "😊 Mix Positive",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100, 1.00, "100 Mix+"),
                    (500, 5.00, "500 Mix+"),
                ],
            },
            "tg_mix_negative": {
                "name": "😤 Mix Negative",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100, 1.00, "100 Mix-"),
                    (500, 5.00, "500 Mix-"),
                ],
            },
        },
    },
    "instagram": {
        "name": "📸 Instagram", "emoji": "📸",
        "services": {
            "ig_followers": {
                "name": "👥 IG Followers",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  1.00,  "100 Followers"),
                    (500,  5.00,  "500 Followers"),
                    (1000, 10.00, "1K Followers"),
                    (5000, 50.00, "5K Followers"),
                ],
            },
            "ig_views": {
                "name": "👁️ IG Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,  0.50, "1K Views"),
                    (5000,  2.50, "5K Views"),
                    (10000, 5.00, "10K Views"),
                ],
            },
            "ig_likes": {
                "name": "❤️ IG Likes",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30, "100 Likes"),
                    (500,  1.50, "500 Likes"),
                    (1000, 3.00, "1K Likes"),
                ],
            },
        },
    },
}


# ═══════════════════════════════════════════════════════════════════════
#  CALLBACK DATA ENCODER  (MD5 hash → avoids Telegram 64-byte limit)
# ═══════════════════════════════════════════════════════════════════════

_cb_map: Dict[str, str] = {}

def _enc(prefix: str, value: str) -> str:
    h   = hashlib.md5(value.encode("utf-8")).hexdigest()[:12]
    key = f"{prefix}:{h}"
    _cb_map[key] = value
    return key

def _dec(data: str, prefix: str) -> Optional[str]:
    if not data.startswith(f"{prefix}:"):
        return None
    return _cb_map.get(data)


# ═══════════════════════════════════════════════════════════════════════
#  DATABASE
# ═══════════════════════════════════════════════════════════════════════

DB_PATH = "smm_bot.db"

def _db():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = _db(); c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id    INTEGER PRIMARY KEY,
            username   TEXT DEFAULT '',
            full_name  TEXT DEFAULT '',
            balance    REAL DEFAULT 0,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS orders (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER,
            provider_oid TEXT DEFAULT '',
            service_name TEXT,
            platform     TEXT,
            link         TEXT DEFAULT '',
            username     TEXT DEFAULT '',
            comment      TEXT DEFAULT '',
            reaction     TEXT DEFAULT '',
            quantity     INTEGER,
            charge_user  REAL,
            charge_cost  REAL DEFAULT 0,
            status       TEXT DEFAULT 'Pending',
            created_at   TEXT
        );
        CREATE TABLE IF NOT EXISTS deposits (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id        INTEGER,
            amount         REAL,
            transaction_id TEXT,
            status         TEXT DEFAULT 'pending',
            created_at     TEXT
        );
        CREATE TABLE IF NOT EXISTS tickets (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER,
            order_id   INTEGER DEFAULT 0,
            type       TEXT,
            message    TEXT,
            screenshot TEXT DEFAULT '',
            status     TEXT DEFAULT 'open',
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE TABLE IF NOT EXISTS service_config (
            platform       TEXT,
            service_key    TEXT,
            provider_id    TEXT DEFAULT '',
            name           TEXT,
            need_link      INTEGER DEFAULT 1,
            need_username  INTEGER DEFAULT 0,
            need_comment   INTEGER DEFAULT 0,
            multi_comment  INTEGER DEFAULT 0,
            reaction_types TEXT DEFAULT '',
            PRIMARY KEY (platform, service_key)
        );
        CREATE TABLE IF NOT EXISTS service_packages (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            platform    TEXT,
            service_key TEXT,
            quantity    INTEGER,
            price       REAL,
            description TEXT DEFAULT '',
            sort_order  INTEGER DEFAULT 0
        );
    """)

    # ── Schema migrations: safely add columns that older DB versions may lack ──
    _migrate_add_column(c, "service_config", "need_username",  "INTEGER DEFAULT 0")
    _migrate_add_column(c, "service_config", "need_comment",   "INTEGER DEFAULT 0")
    _migrate_add_column(c, "service_config", "multi_comment",  "INTEGER DEFAULT 0")
    _migrate_add_column(c, "service_config", "reaction_types", "TEXT DEFAULT ''")
    _migrate_add_column(c, "orders",         "reaction",       "TEXT DEFAULT ''")
    _migrate_add_column(c, "orders",         "charge_cost",    "REAL DEFAULT 0")
    _migrate_add_column(c, "orders",         "username",       "TEXT DEFAULT ''")
    _migrate_add_column(c, "orders",         "comment",        "TEXT DEFAULT ''")
    _migrate_add_column(c, "service_packages", "description",  "TEXT DEFAULT ''")
    _migrate_add_column(c, "service_packages", "sort_order",   "INTEGER DEFAULT 0")
    _migrate_add_column(c, "tickets",        "screenshot",     "TEXT DEFAULT ''")

    # ── Migrate old single fb_reactions row → 7 per-reaction rows ──────
    _migrate_fb_reactions_split(c)
    _migrate_fb_story_reactions_split(c)
    defaults = {
        "smm_api_key":      SMM_API_KEY,
        "smm_api_url":      SMM_API_URL,
        "payment_api_key":  PAYMENT_API_KEY,
        "payment_base_url": PAYMENT_BASE_URL,
        "how_to_buy_video": "",
        "deposit_group_id": _ENV_DEP_GID or "0",
        "order_group_id":   _ENV_ORD_GID or "0",
        "ticket_group_id":  _ENV_TKT_GID or "0",
        "welcome_message":  "",   # custom /start message; empty = use default
    }
    for k, v in defaults.items():
        c.execute("INSERT OR IGNORE INTO settings (key,value) VALUES (?,?)", (k, v))
    conn.commit(); conn.close()
    _load_pkg_cache()
    _load_pid_cache()


def _migrate_fb_reactions_split(cursor):
    """One-time migration: if old 'fb_reactions' row exists in service_config,
    copy its provider_id into each of the 7 per-reaction rows (if not already set),
    then delete the old row and its packages."""
    try:
        old = cursor.execute(
            "SELECT provider_id FROM service_config "
            "WHERE platform='facebook' AND service_key='fb_reactions'"
        ).fetchone()
        if not old:
            return  # Already migrated or never existed
        old_pid = old[0] or ""
        reaction_keys = [
            "fb_reactions_like", "fb_reactions_love", "fb_reactions_haha",
            "fb_reactions_care", "fb_reactions_sad",  "fb_reactions_wow",
            "fb_reactions_angry",
        ]
        reaction_names = {
            "fb_reactions_like":  "👍 FB Like Reactions",
            "fb_reactions_love":  "🥰 FB Love Reactions",
            "fb_reactions_haha":  "😂 FB Haha Reactions",
            "fb_reactions_care":  "🤗 FB Care Reactions",
            "fb_reactions_sad":   "😢 FB Sad Reactions",
            "fb_reactions_wow":   "😮 FB Wow Reactions",
            "fb_reactions_angry": "😡 FB Angry Reactions",
        }
        for rkey in reaction_keys:
            exists = cursor.execute(
                "SELECT 1 FROM service_config WHERE platform='facebook' AND service_key=?",
                (rkey,)).fetchone()
            if not exists:
                cursor.execute(
                    "INSERT INTO service_config "
                    "(platform,service_key,provider_id,name,need_link,need_username,"
                    " need_comment,multi_comment,reaction_types) VALUES (?,?,?,?,1,0,0,0,'')",
                    ("facebook", rkey, old_pid, reaction_names[rkey]))
        # Remove old single row + packages
        cursor.execute(
            "DELETE FROM service_config WHERE platform='facebook' AND service_key='fb_reactions'")
        cursor.execute(
            "DELETE FROM service_packages WHERE platform='facebook' AND service_key='fb_reactions'")
        log.info("Migration: split fb_reactions → 7 per-reaction service rows")
    except Exception as e:
        log.error(f"_migrate_fb_reactions_split: {e}")


def _migrate_fb_story_reactions_split(cursor):
    """One-time migration: split old single 'fb_story_reactions' row into 7 per-reaction rows."""
    try:
        old = cursor.execute(
            "SELECT provider_id FROM service_config "
            "WHERE platform='facebook' AND service_key='fb_story_reactions'"
        ).fetchone()
        if not old:
            return
        old_pid = old[0] or ""
        story_keys = {
            "fb_story_reactions_like":  "👍 Story Like Reactions",
            "fb_story_reactions_love":  "🥰 Story Love Reactions",
            "fb_story_reactions_haha":  "😂 Story Haha Reactions",
            "fb_story_reactions_care":  "🤗 Story Care Reactions",
            "fb_story_reactions_sad":   "😢 Story Sad Reactions",
            "fb_story_reactions_wow":   "😮 Story Wow Reactions",
            "fb_story_reactions_angry": "😡 Story Angry Reactions",
        }
        for rkey, rname in story_keys.items():
            exists = cursor.execute(
                "SELECT 1 FROM service_config WHERE platform='facebook' AND service_key=?",
                (rkey,)).fetchone()
            if not exists:
                cursor.execute(
                    "INSERT INTO service_config "
                    "(platform,service_key,provider_id,name,need_link,"
                    " need_username,need_comment,multi_comment,reaction_types) "
                    "VALUES (?,?,?,?,1,0,0,0,'')",
                    ("facebook", rkey, old_pid, rname))
        cursor.execute(
            "DELETE FROM service_config WHERE platform='facebook' AND service_key='fb_story_reactions'")
        cursor.execute(
            "DELETE FROM service_packages WHERE platform='facebook' AND service_key='fb_story_reactions'")
        log.info("Migration: split fb_story_reactions → 7 per-reaction rows")
    except Exception as e:
        log.error(f"_migrate_fb_story_reactions_split: {e}")


def _migrate_add_column(cursor, table: str, column: str, col_def: str):
    """Add a column to an existing table if it doesn't already exist."""
    try:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")
        log.info(f"Migration: added column {table}.{column}")
    except Exception:
        pass  # Column already exists — normal on fresh or already-migrated DB

# ── In-memory caches ─────────────────────────────────────────────────

_pkg_cache: Dict[str, List[Tuple]] = {}
_pid_cache:  Dict[str, str]         = {}
_pid2_cache: Dict[str, str]         = {}   # combo: secondary provider ID

def _load_pkg_cache():
    global _pkg_cache
    _pkg_cache = {}
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT platform,service_key,quantity,price,description "
                "FROM service_packages ORDER BY sort_order,quantity").fetchall()
        for p, s, qty, price, desc in rows:
            _pkg_cache.setdefault(f"{p}:{s}", []).append((qty, price, desc or ""))
    except Exception as e:
        log.error(f"_load_pkg_cache: {e}")

def _load_pid_cache():
    global _pid_cache, _pid2_cache
    _pid_cache = {}
    _pid2_cache = {}
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT platform,service_key,provider_id,"
                "COALESCE(provider_id2,'') FROM service_config").fetchall()
        for p, s, pid, pid2 in rows:
            _pid_cache[f"{p}:{s}"]  = pid  or ""
            _pid2_cache[f"{p}:{s}"] = pid2 or ""
    except Exception as e:
        log.error(f"_load_pid_cache: {e}")

# ── Settings ─────────────────────────────────────────────────────────

def get_setting(key: str, default: str = "") -> str:
    try:
        with _db() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default
    except Exception:
        return default

def set_setting(key: str, value: str):
    with _db() as conn:
        conn.execute("INSERT OR REPLACE INTO settings (key,value) VALUES (?,?)", (key, value))

# ── Users ─────────────────────────────────────────────────────────────

def ensure_user(uid, username="", full_name=""):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _db() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id,username,full_name,balance,created_at) "
            "VALUES (?,?,?,0,?)", (uid, username or "", full_name or "", now))
        conn.execute("UPDATE users SET username=?,full_name=? WHERE user_id=?",
                     (username or "", full_name or "", uid))

def get_balance(uid: int) -> float:
    with _db() as conn:
        row = conn.execute("SELECT balance FROM users WHERE user_id=?", (uid,)).fetchone()
    return round(float(row[0]), 4) if row else 0.0

def add_balance(uid: int, amount: float):
    with _db() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id,balance,created_at) VALUES (?,0,?)",
            (uid, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount, uid))

def remove_balance(uid: int, amount: float):
    with _db() as conn:
        conn.execute("UPDATE users SET balance=balance-? WHERE user_id=?", (amount, uid))

def get_user(uid: int):
    with _db() as conn:
        return conn.execute(
            "SELECT user_id,username,full_name,balance,created_at "
            "FROM users WHERE user_id=?", (uid,)).fetchone()

def all_user_ids() -> List[int]:
    with _db() as conn:
        return [r[0] for r in conn.execute("SELECT user_id FROM users").fetchall()]

def count_user_orders(uid: int) -> int:
    with _db() as conn:
        row = conn.execute("SELECT COUNT(*) FROM orders WHERE user_id=?", (uid,)).fetchone()
    return row[0] if row else 0

# ── Orders ────────────────────────────────────────────────────────────
# Column index reference:
# 0=id, 1=user_id, 2=provider_oid, 3=service_name, 4=platform,
# 5=link, 6=username, 7=comment, 8=reaction, 9=quantity,
# 10=charge_user, 11=charge_cost, 12=status, 13=created_at

def save_order(user_id, provider_oid, service_name, platform,
               link, username, comment, reaction,
               quantity, charge_user, charge_cost, status="Pending") -> int:
    with _db() as conn:
        cur = conn.execute("""
            INSERT INTO orders
              (user_id,provider_oid,service_name,platform,link,username,comment,reaction,
               quantity,charge_user,charge_cost,status,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (user_id, provider_oid, service_name, platform, link, username, comment,
              reaction, quantity, charge_user, charge_cost, status,
              datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        return cur.lastrowid

def get_order(oid):
    with _db() as conn:
        return conn.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()

def user_orders(uid, limit=25):
    with _db() as conn:
        return conn.execute(
            "SELECT id,service_name,link,quantity,charge_user,status,created_at "
            "FROM orders WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (uid, limit)).fetchall()

def all_orders(limit=50):
    with _db() as conn:
        return conn.execute(
            "SELECT id,user_id,provider_oid,service_name,quantity,charge_user,status,created_at "
            "FROM orders ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

def orders_by_status(statuses: List[str], limit=50):
    ph = ",".join("?" * len(statuses))
    sl = [s.lower() for s in statuses]
    with _db() as conn:
        return conn.execute(
            f"SELECT id,user_id,provider_oid,service_name,quantity,charge_user,status,created_at "
            f"FROM orders WHERE LOWER(status) IN ({ph}) ORDER BY id DESC LIMIT ?",
            (*sl, limit)).fetchall()

def active_orders_for_sync():
    with _db() as conn:
        return conn.execute(
            "SELECT id,provider_oid,user_id,charge_user,status FROM orders "
            "WHERE provider_oid!='' "
            "AND LOWER(status) NOT IN "
            "('completed','complete','partial','canceled','cancelled','failed')"
        ).fetchall()

def non_working_orders():
    """Pending / In Progress / Processing — for admin copy-paste to provider panel."""
    with _db() as conn:
        return conn.execute(
            "SELECT id,user_id,provider_oid,service_name,quantity,charge_user,status,created_at "
            "FROM orders WHERE LOWER(status) IN ('pending','in progress','processing') "
            "ORDER BY id DESC"
        ).fetchall()

def update_order_status(oid, status: str):
    with _db() as conn:
        conn.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))

def try_finalize_order(oid, new_st: str) -> bool:
    """Atomically update status only if order is not already in a terminal state.
    Returns True if the update was applied (i.e. the row was changed).
    Prevents double-refund race between _sync_loop and user refresh_status."""
    terminal = ("completed", "complete", "partial", "canceled", "cancelled", "failed")
    with _db() as conn:
        cur = conn.execute(
            "UPDATE orders SET status=? WHERE id=? AND LOWER(status) NOT IN "
            f"({','.join('?'*len(terminal))})",
            (new_st, oid, *terminal))
        return cur.rowcount > 0

def order_stats() -> Dict[str, int]:
    with _db() as conn:
        def cnt(q, *a): return conn.execute(q, *a).fetchone()[0]
        return dict(
            total    = cnt("SELECT COUNT(*) FROM orders"),
            pending  = cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status)='pending'"),
            progress = cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status) IN ('in progress','processing')"),
            done     = cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status) IN ('completed','complete')"),
            partial  = cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status)='partial'"),
            canceled = cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status) IN ('canceled','cancelled')"),
            failed   = cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status)='failed'"),
        )

# ── Deposits ──────────────────────────────────────────────────────────

def save_deposit(uid, amount, txid):
    with _db() as conn:
        conn.execute(
            "INSERT INTO deposits (user_id,amount,transaction_id,status,created_at) "
            "VALUES (?,?,?,?,?)",
            (uid, amount, txid, "pending",
             datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

def update_deposit_status(txid, status):
    with _db() as conn:
        conn.execute("UPDATE deposits SET status=? WHERE transaction_id=?", (status, txid))

# ── Tickets ───────────────────────────────────────────────────────────

def save_ticket(uid, order_id, ttype, message, screenshot=""):
    with _db() as conn:
        conn.execute(
            "INSERT INTO tickets (user_id,order_id,type,message,screenshot,status,created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (uid, order_id, ttype, message, screenshot or "", "open",
             datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

def ticket_count_24h(uid) -> int:
    since = (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    with _db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE user_id=? AND created_at>=?",
            (uid, since)).fetchone()
    return row[0] if row else 0

# ── Service Config / Packages ─────────────────────────────────────────

def get_all_platforms() -> List[str]:
    platforms = list(PLATFORMS.keys())
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT DISTINCT platform FROM service_config").fetchall()
        for (p,) in rows:
            if p and p not in platforms:
                platforms.append(p)
    except Exception:
        pass
    return platforms

def get_services_for_platform(platform: str) -> List[Tuple[str, str]]:
    result = []
    if platform in PLATFORMS:
        for k, svc in PLATFORMS[platform]["services"].items():
            result.append((k, svc["name"]))
    try:
        with _db() as conn:
            db_rows = conn.execute(
                "SELECT service_key,name FROM service_config WHERE platform=?",
                (platform,)).fetchall()
        existing = {r[0] for r in result}
        for skey, name in db_rows:
            if skey not in existing:
                result.append((skey, name))
    except Exception:
        pass
    return result

def get_service_meta(platform: str, skey: str) -> Dict:
    """Return flags from DB override, fallback to PLATFORMS dict."""
    try:
        with _db() as conn:
            row = conn.execute(
                "SELECT need_link,need_username,need_comment,multi_comment,reaction_types "
                "FROM service_config WHERE platform=? AND service_key=?",
                (platform, skey)).fetchone()
        if row:
            return dict(
                need_link=bool(row[0]), need_username=bool(row[1]),
                need_comment=bool(row[2]), multi_comment=bool(row[3]),
                reaction_types=[x.strip() for x in (row[4] or "").split(",") if x.strip()],
            )
    except Exception:
        pass
    svc = PLATFORMS.get(platform, {}).get("services", {}).get(skey, {})
    return dict(
        need_link=svc.get("need_link", True),
        need_username=svc.get("need_username", False),
        need_comment=svc.get("need_comment", False),
        multi_comment=svc.get("multi_comment", False),
        reaction_types=svc.get("reaction_types", []),
    )

def get_service_name(platform: str, skey: str) -> str:
    try:
        with _db() as conn:
            row = conn.execute(
                "SELECT name FROM service_config WHERE platform=? AND service_key=?",
                (platform, skey)).fetchone()
        if row:
            return row[0]
    except Exception:
        pass
    return PLATFORMS.get(platform, {}).get("services", {}).get(skey, {}).get("name", skey)

def get_packages(platform: str, skey: str) -> List[Tuple]:
    k = f"{platform}:{skey}"
    if k in _pkg_cache:
        return _pkg_cache[k]
    pkgs = PLATFORMS.get(platform, {}).get("services", {}).get(skey, {}).get("packages", [])
    return [(p[0], p[1], p[2] if len(p) > 2 else "") for p in pkgs]

def get_provider_id(platform: str, skey: str) -> str:
    return _pid_cache.get(f"{platform}:{skey}", "")

def get_provider_id2(platform: str, skey: str) -> str:
    """Secondary provider ID for combo services (e.g. views ID for Likes+Views)."""
    return _pid2_cache.get(f"{platform}:{skey}", "")

def save_service_config(platform, skey, provider_id, name,
                         need_link=1, need_username=0, need_comment=0,
                         multi_comment=0, reaction_types=""):
    with _db() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO service_config
            (platform,service_key,provider_id,name,need_link,need_username,
             need_comment,multi_comment,reaction_types)
            VALUES (?,?,?,?,?,?,?,?,?)""",
            (platform, skey, provider_id, name,
             need_link, need_username, need_comment, multi_comment, reaction_types))
    _pid_cache[f"{platform}:{skey}"] = provider_id

def update_provider_id(platform: str, skey: str, provider_id: str):
    """Update only the provider_id column — preserves all other service flags."""
    with _db() as conn:
        existing = conn.execute(
            "SELECT name FROM service_config WHERE platform=? AND service_key=?",
            (platform, skey)).fetchone()
        if existing:
            conn.execute(
                "UPDATE service_config SET provider_id=? WHERE platform=? AND service_key=?",
                (provider_id, platform, skey))
        else:
            # Service not in DB yet (from PLATFORMS dict) — read flags from PLATFORMS and insert
            svc = PLATFORMS.get(platform, {}).get("services", {}).get(skey, {})
            conn.execute("""
                INSERT INTO service_config
                (platform,service_key,provider_id,name,need_link,need_username,
                 need_comment,multi_comment,reaction_types)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (platform, skey, provider_id,
                 svc.get("name", skey),
                 1 if svc.get("need_link", True)     else 0,
                 1 if svc.get("need_username", False) else 0,
                 1 if svc.get("need_comment", False)  else 0,
                 1 if svc.get("multi_comment", False) else 0,
                 ",".join(svc.get("reaction_types", []))))
    _pid_cache[f"{platform}:{skey}"] = provider_id

def update_provider_id_combo(platform: str, skey: str,
                              pid_like: str, pid_view: str) -> None:
    """Save both provider IDs for a combo service.
    provider_id  = likes service ID
    provider_id2 = views service ID
    """
    with _db() as conn:
        existing = conn.execute(
            "SELECT name FROM service_config WHERE platform=? AND service_key=?",
            (platform, skey)).fetchone()
        if existing:
            conn.execute(
                "UPDATE service_config SET provider_id=?, provider_id2=? "
                "WHERE platform=? AND service_key=?",
                (pid_like, pid_view, platform, skey))
        else:
            svc = PLATFORMS.get(platform, {}).get("services", {}).get(skey, {})
            conn.execute(
                "INSERT INTO service_config "
                "(platform,service_key,provider_id,provider_id2,name,need_link,"
                " need_username,need_comment,multi_comment,reaction_types) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (platform, skey, pid_like, pid_view,
                 svc.get("name", skey), 1, 0, 0, 0, ""))
    _pid_cache[f"{platform}:{skey}"]  = pid_like
    _pid2_cache[f"{platform}:{skey}"] = pid_view


def save_packages(platform: str, skey: str, packages: List[Tuple]):
    with _db() as conn:
        conn.execute(
            "DELETE FROM service_packages WHERE platform=? AND service_key=?",
            (platform, skey))
        for i, pkg in enumerate(packages):
            qty, price = pkg[0], pkg[1]
            desc = pkg[2] if len(pkg) > 2 else ""
            conn.execute(
                "INSERT INTO service_packages "
                "(platform,service_key,quantity,price,description,sort_order) "
                "VALUES (?,?,?,?,?,?)",
                (platform, skey, qty, price, desc, i))
    _pkg_cache[f"{platform}:{skey}"] = packages

def delete_package(platform: str, skey: str, qty: int):
    pkgs = [p for p in get_packages(platform, skey) if p[0] != qty]
    save_packages(platform, skey, pkgs)


# ═══════════════════════════════════════════════════════════════════════
#  DEEPLINK REDIRECT PROXY
#  Hides the real payment gateway URL from users.
#  Tokens expire after 10 minutes.
#  Enable by setting SERVER_URL=http://YOUR_IP:8080 in .env
# ═══════════════════════════════════════════════════════════════════════

_redirect_store: Dict[str, Tuple[str, float]] = {}  # token → (url, expiry)

def _make_proxy_url(real_url: str) -> str:
    """Store deeplink and return a proxy URL. Falls back to real URL if SERVER_URL not set."""
    if not SERVER_URL or not real_url:
        return real_url
    token = secrets.token_urlsafe(10)
    _redirect_store[token] = (real_url, time.time() + 600)   # 10-min TTL
    # Prune expired tokens occasionally
    if len(_redirect_store) > 500:
        now = time.time()
        expired = [k for k, v in _redirect_store.items() if v[1] < now]
        for k in expired:
            _redirect_store.pop(k, None)
    return f"{SERVER_URL}/r/{token}"

class _RedirectHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/r/"):
            token = self.path[3:].split("?")[0].split("#")[0]
            entry = _redirect_store.get(token)
            if entry and time.time() < entry[1]:
                self.send_response(302)
                self.send_header("Location", entry[0])
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
        self.send_response(404)
        self.end_headers()

    def log_message(self, *args):
        pass  # suppress access logs

def _start_redirect_server():
    if not SERVER_URL:
        return
    try:
        server = HTTPServer(("0.0.0.0", REDIRECT_PORT), _RedirectHandler)
        log.info(f"Redirect proxy listening on port {REDIRECT_PORT}")
        server.serve_forever()
    except Exception as e:
        log.error(f"Redirect server failed: {e}")


# ═══════════════════════════════════════════════════════════════════════
#  PAYMENT CLIENT
# ═══════════════════════════════════════════════════════════════════════

class PaymentClient:
    """
    payway.sktopupstore.com — ABA PayWay KHQR gateway
    Base URL : https://payway.sktopupstore.com
    Prefix   : /api/aba/payment-gateway/payment

    Endpoints:
      POST /create-payment                   — generate KHQR + deeplink
      POST /check-payment/transaction_id     — check by transaction ID
      POST /check-payment/md5                — check by MD5 hash fallback
    """

    _PREFIX = "/api/aba/payment-gateway/payment"

    @property
    def api_key(self):
        return get_setting("payment_api_key", PAYMENT_API_KEY)

    @property
    def base_url(self):
        return get_setting("payment_base_url", PAYMENT_BASE_URL).rstrip("/")

    def _headers(self):
        key = self.api_key
        return {
            "X-API-Key":     key,
            "Authorization": f"Bearer {key}",
            "Content-Type":  "application/json",
            "Accept":        "application/json",
        }

    def _url(self, path: str) -> str:
        return f"{self.base_url}{self._PREFIX}/{path.lstrip('/')}"

    # ── Create KHQR payment ────────────────────────────────────────────
    def create_payment(self, amount: float, note: str = "SMM Deposit"):
        """
        POST /api/aba/payment-gateway/payment/create-payment
        Body : { amount, currency, note }
        """
        url = self._url("create-payment")
        try:
            r = requests.post(
                url,
                json={"amount": f"{amount:.2f}", "currency": "USD", "note": note},
                headers=self._headers(),
                timeout=15,
            )
            log.info(f"create_payment HTTP {r.status_code}: {r.text[:300]}")
            if r.status_code == 403:
                return {"error": "Payment gateway rejected request (IP not whitelisted). Contact payway.sktopupstore.com support."}
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.error(f"create_payment error: {e}")
            return {"error": str(e)}

    # ── Check payment by Transaction ID ───────────────────────────────
    def check_payment(self, txid: str):
        """
        POST /api/aba/payment-gateway/payment/check-payment/transaction_id
        Body : { transaction_id }
        Falls back to MD5 check if this call fails.
        """
        url = self._url("check-payment/transaction_id")
        try:
            r = requests.post(
                url,
                json={"transaction_id": txid},
                headers=self._headers(),
                timeout=15,
            )
            log.info(f"check_payment(txid) HTTP {r.status_code}: {r.text[:300]}")
            if r.status_code == 403:
                return {"error": "IP not whitelisted"}
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.warning(f"check_payment txid failed ({e}), trying md5 fallback")
            return self._check_by_md5(txid)

    # ── Check payment by MD5 (fallback) ───────────────────────────────
    def _check_by_md5(self, txid: str):
        """
        POST /api/aba/payment-gateway/payment/check-payment/md5
        Body : { md5, transaction_id }
        """
        url = self._url("check-payment/md5")
        try:
            md5 = hashlib.md5(txid.encode()).hexdigest()
            r   = requests.post(
                url,
                json={"md5": md5, "transaction_id": txid},
                headers=self._headers(),
                timeout=15,
            )
            log.info(f"check_payment(md5) HTTP {r.status_code}: {r.text[:300]}")
            if r.status_code == 403:
                return {"error": "IP not whitelisted"}
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.error(f"check_payment md5 error: {e}")
            return {"error": str(e)}

    # ── Expire / cancel (no dedicated endpoint — stop polling) ─────────
    def expire_payment(self, txid: str):
        pass  # Gateway expires automatically; no cancel endpoint documented

    # ── Normalise create-payment response ─────────────────────────────
    @staticmethod
    def parse_create(resp: dict) -> dict:
        """
        Return { txid, qr_string, qr_image, deeplink }
        Unwraps common envelope keys (data / result / payment).
        """
        d = resp
        for wrapper in ("data", "result", "payment"):
            if isinstance(resp.get(wrapper), dict):
                d = resp[wrapper]
                break

        txid = (
            d.get("transaction_id") or d.get("tran_id") or d.get("txid") or
            d.get("id") or d.get("ref") or
            resp.get("transaction_id") or resp.get("tran_id") or ""
        )
        qr_string = (
            d.get("qr_string") or d.get("qr_code") or d.get("khqr") or
            d.get("qr") or
            resp.get("qr_string") or resp.get("qr_code") or resp.get("khqr") or ""
        )
        qr_image = (
            d.get("qr_image") or d.get("qr_url") or d.get("image_url") or
            d.get("image") or
            resp.get("qr_image") or resp.get("qr_url") or ""
        )
        deeplink = (
            d.get("deeplink") or d.get("deep_link") or d.get("abapay_deeplink") or
            d.get("app_link") or
            resp.get("deeplink") or resp.get("deep_link") or ""
        )
        return dict(
            txid=str(txid),
            qr_string=str(qr_string),
            qr_image=str(qr_image),
            deeplink=str(deeplink),
        )

    # ── Normalise check-payment response ──────────────────────────────
    @staticmethod
    def parse_check(resp: dict) -> str:
        """
        Returns: 'paid' | 'pending' | 'expired' | 'failed'
        """
        d = resp
        for wrapper in ("data", "result", "payment"):
            if isinstance(resp.get(wrapper), dict):
                d = resp[wrapper]
                break

        if d.get("paid") is True or resp.get("paid") is True:
            return "paid"

        st = str(
            d.get("status") or d.get("payment_status") or d.get("tran_status") or
            resp.get("status") or resp.get("payment_status") or ""
        ).upper().strip()

        if st in {"SUCCESS", "PAID", "APPROVED", "COMPLETED", "COMPLETE",
                  "CONFIRMED", "DONE", "1", "TRUE"}:
            return "paid"
        if st in {"EXPIRED", "EXPIRE", "TIMEOUT", "CANCELLED", "CANCELED"}:
            return "expired"
        if st in {"FAILED", "FAIL", "ERROR", "REJECTED", "DECLINED"}:
            return "failed"
        return "pending"

payment_client = PaymentClient()


# ═══════════════════════════════════════════════════════════════════════
#  SMM PANEL API
# ═══════════════════════════════════════════════════════════════════════

def smm_request(**kwargs):
    url = SMM_API_URL  # locked — never read from DB
    key = get_setting("smm_api_key", SMM_API_KEY)
    kwargs["key"] = key
    try:
        r = requests.post(url, data=kwargs, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        log.error(f"smm_request: {e}")
        return {"error": str(e)}

def smm_create_order(service_id, link, quantity,
                     username="", comment="", reaction=""):
    p = {"action": "add", "service": service_id,
         "link": link, "quantity": quantity}
    if username: p["username"]  = username
    if comment:  p["comments"]  = comment
    if reaction: p["reaction"]  = reaction
    return smm_request(**p)

def smm_check_order(provider_oid):
    return smm_request(action="status", order=provider_oid)

def smm_cancel_order(provider_oid):
    return smm_request(action="cancel", orders=provider_oid)


# ═══════════════════════════════════════════════════════════════════════
#  STATE MACHINE
# ═══════════════════════════════════════════════════════════════════════

_states: Dict[int, Dict] = {}
active_deposits: Dict[int, bool] = {}

def set_state(uid: int, _step: str, **data):
    """Spread-safe: _step param name avoids clash with 'step' key in **data."""
    data.pop("step", None)
    _states[uid] = {"step": _step, **data}

def get_state(uid: int) -> Dict:
    return _states.get(uid, {})

def clear_state(uid: int):
    _states.pop(uid, None)


# ═══════════════════════════════════════════════════════════════════════
#  HELPERS & FORMATTERS
# ═══════════════════════════════════════════════════════════════════════

def _h(t) -> str:
    return html.escape(str(t))

def _strip_btn(text: str) -> str:
    """Strip leading emoji (+ optional variation selector U+FE0F) + one space.
    Works whether Telegram appended \\uFE0F or not.
    '📱 📘 Facebook'          -> '📘 Facebook'
    '📦\\uFE0F 👤 Followers'  -> '👤 Followers'
    """
    i = 0
    if i < len(text) and ord(text[i]) > 0x2000:   # skip leading emoji
        i += 1
    if i < len(text) and text[i] == '\ufe0f':       # skip variation selector
        i += 1
    if i < len(text) and text[i] == ' ':            # skip separator space
        i += 1
    return text[i:]

def _strip_svc_btn(text: str) -> str:
    """Strip '📦 ' prefix AND trailing ' [current_id]' suffix.
    '📦 👤 FB Followers [1424]' -> '👤 FB Followers'
    '📦 👤 FB Followers [—]'   -> '👤 FB Followers'
    '📦 👤 FB Followers'        -> '👤 FB Followers'  (no suffix)
    """
    raw = _strip_btn(text)
    bracket = raw.rfind(' [')
    if bracket != -1:
        raw = raw[:bracket]
    return raw.strip()

def _sep():
    return "─" * 30

def _box(title: str) -> str:
    return f"{'═'*28}\n  {title}\n{'═'*28}"

def _fmt_qty(qty: int) -> str:
    if qty >= 1_000_000:
        return f"{qty//1_000_000}M" if qty % 1_000_000 == 0 else f"{qty/1_000_000:.1f}M"
    if qty >= 1_000:
        return f"{qty//1_000}K" if qty % 1_000 == 0 else f"{qty/1_000:.1f}K"
    return str(qty)

def _pkg_tier(idx: int, total: int) -> str:
    """Position-based tier emoji: 💯 → 🔥 → 🚀 → 🏆."""
    if total <= 1:
        return "💯"
    ratio = idx / (total - 1)
    if ratio < 0.30:   return "💯"
    elif ratio < 0.60: return "🔥"
    elif ratio < 0.90: return "🚀"
    else:              return "🏆"

def _pkg_btn_label(idx: int, total: int,
                   qty: int, price: float, desc: str) -> str:
    tier  = _pkg_tier(idx, total)
    label = desc if desc else _fmt_qty(qty)
    return f"{tier} {label} — ${price:.2f}"

STATUS_EMOJI = {
    "pending":    "⏳", "processing": "🔄", "in progress": "🔄",
    "completed":  "✅", "complete":   "✅", "partial":     "⚠️",
    "canceled":   "❌", "cancelled":  "❌", "failed":      "💥",
}

def _sem(s: str) -> str:
    return STATUS_EMOJI.get(s.lower(), "📋")

def _strip_count(text: str) -> str:
    return re.sub(r"\s*\(\d+\)$", "", text.strip())

def send_msg(chat_id, text: str, **kwargs):
    try:
        return bot.send_message(chat_id, text, parse_mode="HTML", **kwargs)
    except Exception as e:
        log.error(f"send_msg {chat_id}: {e}")

def send_group(setting_key: str, text: str, photo_id: str = ""):
    try:
        gid = int(get_setting(setting_key, "0"))
        if not gid:
            return
        if photo_id:
            bot.send_photo(gid, photo_id, caption=text, parse_mode="HTML")
        else:
            bot.send_message(gid, text, parse_mode="HTML")
    except Exception as e:
        log.error(f"send_group {setting_key}: {e}")

def _try_delete(m):
    try:
        bot.delete_message(m.chat.id, m.message_id)
    except Exception:
        pass

def _try_edit(m, text: str):
    try:
        bot.edit_message_text(text, chat_id=m.chat.id,
                              message_id=m.message_id, parse_mode="HTML")
    except Exception:
        send_msg(m.chat.id, text)


# ═══════════════════════════════════════════════════════════════════════
#  KEYBOARDS
# ═══════════════════════════════════════════════════════════════════════

def main_menu(uid):
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    mk.add(KeyboardButton("👤 Account"),
           KeyboardButton("💰 Add Funds"),
           KeyboardButton("🛒 Services"),
           KeyboardButton("🎫 Tickets"),
           KeyboardButton("📜 Order History"),
           KeyboardButton("📖 How to Buy"))
    return mk

def admin_menu():
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    mk.add(KeyboardButton("📂 View Services"),
           KeyboardButton("➕ Add Platform"),
           KeyboardButton("🗑️ Del Platform"),
           KeyboardButton("📦 Add Service"),
           KeyboardButton("✏️ Edit Packages"),
           KeyboardButton("💲 Edit Prices"),
           KeyboardButton("🔗 Set Provider ID"),
           KeyboardButton("📊 Orders Mgmt"),
           KeyboardButton("💵 Payment Mgmt"),
           KeyboardButton("📢 Broadcast"),
           KeyboardButton("🎬 Setup Video"),
           KeyboardButton("💬 Welcome Msg"),
           KeyboardButton("⚙️ Settings"),
           KeyboardButton("👤 User Mode"))
    return mk

def back_cancel():
    mk = ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
    mk.add(KeyboardButton("🔙 Cancel"))
    return mk


# ═══════════════════════════════════════════════════════════════════════
#  /start  &  /admin
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(commands=["start"])
def cmd_start(msg):
    uid   = msg.from_user.id
    uname = msg.from_user.username or ""
    fname = ((msg.from_user.first_name or "") + " " +
             (msg.from_user.last_name  or "")).strip()
    display_name = fname or uname or str(uid)
    ensure_user(uid, uname, fname)
    clear_state(uid)

    custom = get_setting("welcome_message", "").strip()
    if custom:
        # Replace {name} placeholder with user's display name
        text = custom.replace("{name}", _h(display_name))
    else:
        text = (
            f"{_box('🎯 SMM SPEED PANEL')}\n\n"
            f"👋 ស្វាគមន៍, <b>{_h(display_name)}</b>!\n\n"
            "📊 SMM Services រហ័ស & ជឿទុកចិត្ត\n"
            "💳 KHQR Auto-Payment\n\n"
            "🔽 ជ្រើសរើស:"
        )
    send_msg(msg.chat.id, text, reply_markup=main_menu(uid))

@bot.message_handler(commands=["admin"])
def cmd_admin(msg):
    uid = msg.from_user.id
    if uid not in ADMIN_IDS:
        send_msg(msg.chat.id, "❌ Access denied.")
        return
    clear_state(uid)
    send_msg(msg.chat.id,
        f"{_box('🔐 ADMIN PANEL')}\n\nជ្រើសរើស:",
        reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  USER — ACCOUNT
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(func=lambda m: m.text == "👤 Account")
def user_account(msg):
    uid = msg.from_user.id
    ensure_user(uid, msg.from_user.username or "")
    bal   = get_balance(uid)
    total = count_user_orders(uid)
    send_msg(msg.chat.id,
        f"{_box('👤 ACCOUNT INFO')}\n\n"
        f"🆔 User ID: <code>{uid}</code>\n"
        f"💰 Balance: <b>${bal:.4f}</b>\n"
        f"📦 Total Orders: <b>{total}</b>",
        reply_markup=main_menu(uid))


# ═══════════════════════════════════════════════════════════════════════
#  USER — ADD FUNDS  (KHQR auto-pay)
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(func=lambda m: m.text == "💰 Add Funds")
def user_add_funds(msg):
    uid = msg.from_user.id
    if active_deposits.get(uid):
        send_msg(msg.chat.id,
            "⏳ មានការដាក់លុយកំពុងរង់ចាំ. /start ម្ដងទៀត.")
        return
    set_state(uid, "deposit_amount")
    send_msg(msg.chat.id,
        f"{_box('💰 ADD FUNDS')}\n\n"
        "💵 បញ្ចូលចំនួន <b>USD</b> (min $0.01):\n\n"
        "ឧទាហរណ៍: <code>5</code> ឬ <code>10.50</code>",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "deposit_amount")
def handle_deposit_amount(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid)
        send_msg(msg.chat.id, "❌ បានបោះបង់.", reply_markup=main_menu(uid))
        return
    try:
        amount = round(float(msg.text.strip()), 2)
        if amount < 0.01:
            raise ValueError
    except ValueError:
        send_msg(msg.chat.id,
            "❌ ចំនួនអប្បបរមា <b>$0.01</b>. "
            "ឧទាហរណ៍: <code>5</code>")
        return

    pdata = payment_client.create_payment(amount, note=f"SMM ${amount:.2f}")
    if pdata.get("error"):
        send_msg(msg.chat.id,
            f"❌ Payment gateway error:\n{_h(str(pdata['error']))}")
        clear_state(uid)
        return

    parsed     = PaymentClient.parse_create(pdata)
    txid       = parsed["txid"]
    qr_str     = parsed["qr_string"]
    qr_img_url = parsed["qr_image"]

    if not txid:
        send_msg(msg.chat.id,
            "❌ <b>Payment gateway error:</b>\n"
            "Could not extract transaction ID from response.\n"
            "Please try again or contact support.",
            reply_markup=main_menu(uid))
        clear_state(uid)
        return
    deeplink   = parsed["deeplink"]

    save_deposit(uid, amount, txid)
    caption = (
        f"{_box('💳 KHQR PAYMENT')}\n\n"
        f"💵 ចំនួន: <b>${amount:.2f}</b>\n"
        f"🆔 Ref: <code>{txid}</code>\n\n"
        "📱 Scan QR ជាមួយ ABA / banking app.\n"
        "⏳ Auto-check រយៈពេល 5 នាទី..."
    )
    try:
        if qr_img_url and qr_img_url.startswith("http"):
            bot.send_photo(msg.chat.id, qr_img_url,
                           caption=caption, parse_mode="HTML")
        elif qr_str:
            qr  = qrcode.make(qr_str)
            bio = BytesIO(); qr.save(bio, "PNG"); bio.seek(0)
            bot.send_photo(msg.chat.id, bio,
                           caption=caption, parse_mode="HTML")
        else:
            send_msg(msg.chat.id, caption, disable_web_page_preview=True)
    except Exception:
        send_msg(msg.chat.id, caption, disable_web_page_preview=True)

    clear_state(uid)
    active_deposits[uid] = True

    send_group("deposit_group_id",
        f"💰 <b>New Deposit</b>\n"
        f"👤 UID: <code>{uid}</code>\n"
        f"💵 ${amount:.2f}\n"
        f"🔑 TxID: <code>{txid}</code>")

    def _poll():
        deadline = time.time() + 300
        while time.time() < deadline:
            time.sleep(6)
            if not txid:
                break
            try:
                res = payment_client.check_payment(txid)
                if res.get("error"):
                    log.warning(f"poll {txid} check error: {res['error']}")
                    continue
                st = PaymentClient.parse_check(res)
                if st == "paid":
                    add_balance(uid, amount)
                    active_deposits.pop(uid, None)
                    update_deposit_status(txid, "completed")
                    send_msg(msg.chat.id,
                        f"✅ <b>Payment Confirmed!</b>\n\n"
                        f"💵 <b>${amount:.2f}</b> បានបន្ថែម.\n"
                        f"💰 Balance: <b>${get_balance(uid):.4f}</b>",
                        reply_markup=main_menu(uid))
                    send_group("deposit_group_id",
                        f"✅ <b>Payment OK</b> — "
                        f"UID <code>{uid}</code> | ${amount:.2f}")
                    return
                if st in ("expired", "failed"):
                    active_deposits.pop(uid, None)
                    update_deposit_status(txid, st)
                    send_msg(msg.chat.id,
                        f"❌ Payment {st.title()}. "
                        "សូមព្យាយាមម្ដងទៀត.",
                        reply_markup=main_menu(uid))
                    return
            except Exception as e:
                log.error(f"poll {txid}: {e}")
        active_deposits.pop(uid, None)
        payment_client.expire_payment(txid)
        send_msg(msg.chat.id,
            f"⏰ <b>Payment window expired.</b>\n"
            "ប្រសិនបើបង់ហើយ submit ticket ជាមួយ screenshot.\n"
            f"Ref: <code>{txid}</code>",
            reply_markup=main_menu(uid))

    threading.Thread(target=_poll, daemon=True).start()


# ═══════════════════════════════════════════════════════════════════════
#  USER — SERVICES
#
#  Flow:
#    Platform selected
#      → if reaction service:  show reaction picker FIRST
#        → reaction picked     → show packages
#      → else:                 show packages directly
#    Package selected           → collect inputs sequentially:
#      1. link      (if need_link)
#      2. username  (if need_username)   ← TikTok Comments
#      3. comment   (if need_comment)   ← FB Comments (multi-line)
#    All inputs done             → show order confirmation
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(func=lambda m: m.text == "🛒 Services")
def user_services(msg):
    ensure_user(msg.from_user.id,
                msg.from_user.username or "",
                ((msg.from_user.first_name or "") + " " +
                 (msg.from_user.last_name  or "")).strip())
    _show_platforms(msg.chat.id, msg.from_user.id)

def _show_platforms(chat_id, uid):
    platforms = get_all_platforms()
    mk = InlineKeyboardMarkup(row_width=2)
    for plat in platforms:
        pd   = PLATFORMS.get(plat, {})
        name = pd.get("name", plat.capitalize())
        mk.add(InlineKeyboardButton(name, callback_data=_enc("P", plat)))
    mk.row(InlineKeyboardButton("🏠 Main Menu", callback_data="svc:home"))
    send_msg(chat_id,
        f"{_box('🛒 SERVICES')}\n\n📱 ជ្រើស Platform:",
        reply_markup=mk)

def _show_services(chat_id, uid, platform: str):
    svcs = get_services_for_platform(platform)
    if not svcs:
        send_msg(chat_id,
            f"⚠️ មិនទាន់មានសេវាកម្មនៅ <b>{_h(platform)}</b>.")
        return
    pd   = PLATFORMS.get(platform, {})
    name = pd.get("name", platform.capitalize())
    mk = InlineKeyboardMarkup(row_width=1)
    for skey, sname in svcs:
        mk.add(InlineKeyboardButton(
            sname, callback_data=_enc("S", f"{platform}|{skey}")))
    mk.row(InlineKeyboardButton(
        "🔙 Platforms", callback_data="svc:platforms"))
    send_msg(chat_id,
        f"<b>{_h(name)}</b>\n\n📦 ជ្រើសសេវាកម្ម:",
        reply_markup=mk)

def _show_reaction_picker(chat_id, uid, platform: str, skey: str):
    """Step before packages for reaction-type services."""
    meta  = get_service_meta(platform, skey)
    sname = get_service_name(platform, skey)
    set_state(uid, "picking_reaction",
              platform=platform, service_key=skey,
              service_name=sname, **meta)
    mk = InlineKeyboardMarkup(row_width=3)
    for rt in meta["reaction_types"]:
        mk.add(InlineKeyboardButton(
            rt, callback_data=_enc("R", f"{platform}|{skey}|{rt}")))
    mk.row(InlineKeyboardButton(
        "🔙 Back", callback_data=_enc("P", platform)))
    send_msg(chat_id,
        f"👍 <b>{_h(sname)}</b>\n\n🎭 ជ្រើស Reaction Type:",
        reply_markup=mk)

def _show_packages(chat_id, uid, platform: str, skey: str,
                   reaction: str = ""):
    pkgs  = get_packages(platform, skey)
    sname = get_service_name(platform, skey)
    meta  = get_service_meta(platform, skey)
    if not pkgs:
        send_msg(chat_id,
            f"⚠️ មិនទាន់មាន packages សម្រាប់ <b>{_h(sname)}</b>.\n"
            "Contact admin.")
        return
    total = len(pkgs)
    mk    = InlineKeyboardMarkup(row_width=1)
    for idx, pkg in enumerate(pkgs):
        qty, price, desc = pkg[0], pkg[1], pkg[2] if len(pkg) > 2 else ""
        label = _pkg_btn_label(idx, total, qty, price, desc)
        mk.add(InlineKeyboardButton(
            label,
            callback_data=_enc("PKG", f"{platform}|{skey}|{qty}|{price}|{reaction}")))
    mk.row(InlineKeyboardButton(
        "🔙 Back", callback_data=_enc("S", f"{platform}|{skey}")))

    set_state(uid, "picking_package",
              platform=platform, service_key=skey,
              service_name=sname, reaction=reaction, **meta)

    hdr = f"🎭 <b>{_h(reaction)}</b>\n\n" if reaction else ""
    send_msg(chat_id,
        f"📦 <b>{_h(sname)}</b>\n\n{hdr}🛍️ ជ្រើស Package:",
        reply_markup=mk)

# ── Service callbacks ────────────────────────────────────────────────

@bot.callback_query_handler(func=lambda c: c.data == "svc:home")
def cb_svc_home(call):
    bot.answer_callback_query(call.id)
    _try_delete(call.message)
    send_msg(call.message.chat.id, "🏠", reply_markup=main_menu(call.from_user.id))

@bot.callback_query_handler(func=lambda c: c.data == "svc:platforms")
def cb_svc_platforms(call):
    bot.answer_callback_query(call.id)
    _try_delete(call.message)
    _show_platforms(call.message.chat.id, call.from_user.id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("P:"))
def cb_platform(call):
    platform = _dec(call.data, "P")
    bot.answer_callback_query(call.id)
    if not platform:
        return
    _try_delete(call.message)
    _show_services(call.message.chat.id, call.from_user.id, platform)

@bot.callback_query_handler(func=lambda c: c.data.startswith("S:"))
def cb_service(call):
    val = _dec(call.data, "S")
    bot.answer_callback_query(call.id)
    if not val:
        return
    _try_delete(call.message)
    platform, skey = val.split("|", 1)
    meta = get_service_meta(platform, skey)
    # FB Reactions: show reaction picker BEFORE packages
    if meta["reaction_types"]:
        _show_reaction_picker(call.message.chat.id, call.from_user.id,
                              platform, skey)
    else:
        _show_packages(call.message.chat.id, call.from_user.id, platform, skey)

@bot.callback_query_handler(func=lambda c: c.data.startswith("R:"))
def cb_reaction(call):
    val = _dec(call.data, "R")
    bot.answer_callback_query(call.id)
    if not val:
        return
    _try_delete(call.message)
    platform, skey, reaction = val.split("|", 2)
    _show_packages(call.message.chat.id, call.from_user.id,
                   platform, skey, reaction)

@bot.callback_query_handler(func=lambda c: c.data.startswith("PKG:"))
def cb_package(call):
    val = _dec(call.data, "PKG")
    bot.answer_callback_query(call.id)
    if not val:
        return
    _try_delete(call.message)
    parts    = val.split("|")
    platform = parts[0]
    skey     = parts[1]
    qty      = int(parts[2])
    price    = float(parts[3])
    reaction = parts[4] if len(parts) > 4 else ""

    uid   = call.from_user.id
    meta  = get_service_meta(platform, skey)
    sname = get_service_name(platform, skey)

    set_state(uid, "order_input",
              platform=platform, service_key=skey,
              service_name=sname, quantity=qty,
              total_price=price, reaction=reaction, **meta)
    _next_order_input(call.message.chat.id, uid)

# ── Order input collection ────────────────────────────────────────────

def _next_order_input(chat_id, uid):
    """Ask for the next required field, or show confirmation if all done."""
    st = get_state(uid)
    if st.get("need_link") and "link" not in st:
        send_msg(chat_id, "🔗 បញ្ចូល <b>Link / URL</b>:", reply_markup=back_cancel())
        return
    if st.get("need_username") and "username" not in st:
        send_msg(chat_id, "👤 បញ្ចូល <b>Username</b>:", reply_markup=back_cancel())
        return
    if st.get("need_comment") and "comment" not in st:
        if st.get("multi_comment"):
            send_msg(chat_id,
                "💬 បញ្ចូល <b>Comments</b> (មួយ comment មួយបន្ទាត់):\n\n"
                "ឧទាហរណ៍:\n<code>Hi\nNice post\nGreat video\nhello bro</code>",
                reply_markup=back_cancel())
        else:
            send_msg(chat_id, "💬 បញ្ចូល <b>Comment</b>:", reply_markup=back_cancel())
        return
    _show_order_confirm(chat_id, uid)

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "order_input")
def handle_order_input(msg):
    uid = msg.from_user.id
    st  = get_state(uid)

    if msg.text == "🔙 Cancel":
        clear_state(uid)
        send_msg(msg.chat.id, "❌ បានបោះបង់.", reply_markup=main_menu(uid))
        return

    if st.get("need_link") and "link" not in st:
        set_state(uid, "order_input", **st, link=msg.text.strip())
        _next_order_input(msg.chat.id, uid)
        return

    if st.get("need_username") and "username" not in st:
        set_state(uid, "order_input", **st, username=msg.text.strip())
        _next_order_input(msg.chat.id, uid)
        return

    if st.get("need_comment") and "comment" not in st:
        set_state(uid, "order_input", **st, comment=msg.text.strip())
        _next_order_input(msg.chat.id, uid)
        return

    # Unexpected text — show confirm again
    _show_order_confirm(msg.chat.id, uid)

def _show_order_confirm(chat_id, uid):
    st    = get_state(uid)
    bal   = get_balance(uid)
    total = st.get("total_price", 0.0)
    ok    = bal >= total

    lines = [
        f"{_box('📋 ORDER SUMMARY')}\n",
        f"📦 Service: <b>{_h(st.get('service_name',''))}</b>",
        f"🔢 Qty:     <b>{st.get('quantity',0):,}</b>",
        f"💵 Total:   <b>${total:.2f}</b>",
        f"💰 Balance: <b>${bal:.4f}</b>",
    ]
    if st.get("reaction"): lines.append(f"🎭 Reaction: <b>{_h(st['reaction'])}</b>")
    if st.get("link"):
        lines.append(f"🔗 Link: <code>{_h(st['link'][:80])}</code>")
    if st.get("username"):
        lines.append(f"👤 Username: <code>{_h(st['username'])}</code>")
    if st.get("comment"):
        cmt = st["comment"]
        lines.append(f"💬 Comment: <code>{_h(cmt[:100])}</code>"
                     + ("..." if len(cmt) > 100 else ""))
    lines.append("")
    lines.append("✅ Balance គ្រប់គ្រាន់" if ok else "❌ Balance មិនគ្រប់!")

    mk = InlineKeyboardMarkup()
    if ok:
        mk.row(
            InlineKeyboardButton("✅ Confirm",
                                 callback_data=f"ORD:confirm:{uid}"),
            InlineKeyboardButton("❌ Cancel",
                                 callback_data=f"ORD:cancel:{uid}"),
        )
    else:
        mk.row(InlineKeyboardButton(
            "💰 Add Funds", callback_data="svc:home"))
        mk.row(InlineKeyboardButton(
            "❌ Cancel", callback_data=f"ORD:cancel:{uid}"))

    send_msg(chat_id, "\n".join(lines), reply_markup=mk)

@bot.callback_query_handler(func=lambda c: c.data.startswith("ORD:"))
def cb_order_action(call):
    parts  = call.data.split(":", 2)
    action = parts[1]
    uid    = int(parts[2])

    if call.from_user.id != uid:
        bot.answer_callback_query(call.id, "❌ Not your order")
        return

    if action == "cancel":
        bot.answer_callback_query(call.id, "❌ Cancelled")
        clear_state(uid)
        _try_edit(call.message, "❌ <b>Cancelled</b>")
        send_msg(call.message.chat.id, "🏠", reply_markup=main_menu(uid))
        return

    # ── confirm ──────────────────────────────────────────────────────
    st = get_state(uid)
    if st.get("step") != "order_input":
        bot.answer_callback_query(call.id, "❌ No pending order")
        return
    bal   = get_balance(uid)
    total = st.get("total_price", 0.0)
    if bal < total:
        bot.answer_callback_query(
            call.id, f"❌ Balance ${bal:.4f} < ${total:.2f}")
        return

    skey = st["service_key"]
    pid  = get_provider_id(st["platform"], skey)
    if not pid:
        bot.answer_callback_query(call.id)
        _try_edit(call.message,
            "\xe2\x9d\x8c <b>Service not configured.</b>\n"
            "Provider ID missing. Contact admin.")
        clear_state(uid)
        return

    # Combo service: requires 2 provider IDs
    is_combo = skey in COMBO_SERVICES
    if is_combo:
        pid_view = get_provider_id2(st["platform"], skey)
        if not pid_view:
            bot.answer_callback_query(call.id)
            _try_edit(call.message,
                "\xe2\x9d\x8c <b>Combo not configured.</b>\n"
                "Views Provider ID missing. Contact admin.")
            clear_state(uid)
            return

    bot.answer_callback_query(call.id, "\xe2\x8f\xb3 Processing...")

    if is_combo:
        ratio    = COMBO_LIKE_RATIO.get(skey, 10)
        view_qty = st["quantity"]
        like_qty = max(1, view_qty // ratio)
        link     = st.get("link", "")
        res_like = smm_create_order(service_id=pid,      link=link, quantity=like_qty)
        res_view = smm_create_order(service_id=pid_view, link=link, quantity=view_qty)
        err = res_like.get("error") or res_view.get("error")
        if err:
            _try_edit(call.message,
                f"\xe2\x9d\x8c <b>Combo Order Failed</b>\n\n{_h(str(err)[:300])}")
            clear_state(uid)
            return
        def _oid(r): return str(r.get("order") or r.get("order_id") or r.get("id") or r.get("orderId") or "")
        oid_like = _oid(res_like)
        oid_view = _oid(res_view)
        provider_oid = f"{oid_like},{oid_view}"
    else:
        result = smm_create_order(
            service_id = pid,
            link       = st.get("link", ""),
            quantity   = st["quantity"],
            username   = st.get("username", ""),
            comment    = st.get("comment", ""),
            reaction   = st.get("reaction", ""),
        )
        if "error" in result:
            _try_edit(call.message,
                f"\xe2\x9d\x8c <b>Order Failed</b>\n\n{_h(str(result['error'])[:300])}")
            clear_state(uid)
            return
        provider_oid = str(
            result.get("order") or result.get("order_id") or
            result.get("id")    or result.get("orderId") or ""
        )

    remove_balance(uid, total)
    order_id = save_order(
        user_id      = uid,
        provider_oid = provider_oid,
        service_name = st["service_name"],
        platform     = st["platform"],
        link         = st.get("link", ""),
        username     = st.get("username", ""),
        comment      = st.get("comment", ""),
        reaction     = st.get("reaction", ""),
        quantity     = st["quantity"],
        charge_user  = total,
        charge_cost  = total * 0.7,
    )
    clear_state(uid)

    _try_edit(call.message,
        f"\xe2\x9c\x85 <b>Order Placed!</b>\n\n"
        f"\xf0\x9f\x86\x94 Order ID: <b>#{order_id}</b>\n"
        f"\xf0\x9f\x93\xa6 Service:  <b>{_h(st['service_name'])}</b>\n"
        f"\xf0\x9f\x94\xa2 Qty:      <b>{st['quantity']:,}</b>\n"
        f"\xf0\x9f\x92\xb5 Charged:  <b>${total:.2f}</b>\n"
        f"\xf0\x9f\x92\xb0 Balance:  <b>${get_balance(uid):.4f}</b>")
    send_msg(call.message.chat.id, "\xf0\x9f\x8f\xa0", reply_markup=main_menu(uid))

    combo_detail = ""
    if is_combo:
        combo_detail = (
            f"\n\xf0\x9f\x91\x8d Likes OID: <code>{oid_like or '\xe2\x80\x94'}</code>"
            f"\n\xf0\x9f\x91\x80 Views OID: <code>{oid_view or '\xe2\x80\x94'}</code>"
            f"\n\xf0\x9f\x91\x8d {like_qty:,} Likes + \xf0\x9f\x91\x80 {view_qty:,} Views"
        )
    send_group("order_group_id",
        f"\xf0\x9f\x93\xa6 <b>New Order</b>\n"
        f"\xf0\x9f\x91\xa4 UID: <code>{uid}</code>\n"
        f"\xf0\x9f\x86\x94 Bot Order:   <b>#{order_id}</b>\n"
        f"\xf0\x9f\x93\x8a Provider OID: <code>{provider_oid or '\xe2\x80\x94'}</code>"
        f"{combo_detail}\n"
        f"\xf0\x9f\x93\xa6 {_h(st['service_name'])}\n"
        f"\xf0\x9f\x94\xa2 {st['quantity']:,} | \xf0\x9f\x92\xb5 ${total:.2f}\n"
        f"\xf0\x9f\x94\x97 {_h(st.get('link','')[:80])}")


# ═══════════════════════════════════════════════════════════════════════
#  USER — ORDER HISTORY
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(func=lambda m: m.text == "📜 Order History")
def user_order_history(msg):
    uid  = msg.from_user.id
    ensure_user(uid, msg.from_user.username or "")
    rows = user_orders(uid)
    if not rows:
        send_msg(msg.chat.id, "📭 មិនទាន់មាន orders.",
                 reply_markup=main_menu(uid))
        return
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    mk.add(KeyboardButton("🔄 Refresh Status"),
           KeyboardButton("🔙 Back to Menu"))
    text = f"{_box('📜 ORDER HISTORY')}\n\n"
    for oid, sname, link, qty, charge, status, created in rows:
        em = _sem(status)
        text += (
            f"🆔 <b>#{oid}</b>  {em} {_h(status)}\n"
            f"📦 {_h(sname[:40])}\n"
            f"🔢 {qty:,} | 💵 ${charge:.4f}\n"
            f"🕐 {created}\n{_sep()}\n"
        )
    if len(text) > 4000:
        text = text[:3900] + "\n...(truncated)"
    send_msg(msg.chat.id, text, reply_markup=mk)

@bot.message_handler(func=lambda m: m.text == "🔄 Refresh Status")
def refresh_status(msg):
    uid = msg.from_user.id
    send_msg(msg.chat.id, "⏳ Checking...")
    with _db() as conn:
        actives = conn.execute(
            "SELECT id,provider_oid,status FROM orders "
            "WHERE user_id=? AND provider_oid!='' "
            "AND LOWER(status) NOT IN "
            "('completed','complete','partial','canceled','cancelled','failed')",
            (uid,)).fetchall()
    updated = 0
    for oid, poid, old_st in actives:
        try:
            res    = smm_check_order(poid)
            new_st = res.get("status", "")
            if new_st and new_st.lower() != old_st.lower():
                applied = try_finalize_order(oid, new_st)
                if applied:
                    updated += 1
                    if new_st.lower() in ("canceled", "cancelled", "failed"):
                        order = get_order(oid)
                        if order:
                            add_balance(uid, order[10])
                            send_msg(uid,
                                f"📢 Order <b>#{oid}</b> — {new_st}\n"
                                f"💰 Refunded: ${order[10]:.4f}")
        except Exception:
            pass
    rows = user_orders(uid)
    text = f"{_box('🔄 REFRESHED')}\n\n✅ {updated} updated\n\n"
    for oid, sname, link, qty, charge, status, created in rows:
        em = _sem(status)
        text += (f"🆔 <b>#{oid}</b>  {em} {_h(status)}\n"
                 f"📦 {_h(sname[:35])}\n"
                 f"🔢 {qty:,} | 💵 ${charge:.4f}\n{_sep()}\n")
    if len(text) > 4000:
        text = text[:3900] + "\n..."
    send_msg(msg.chat.id, text, reply_markup=main_menu(uid))


# ═══════════════════════════════════════════════════════════════════════
#  USER — TICKETS
#  Types: Speed Up / Cancel / ដាក់លុយអត់ចូល
#  Flow: Type → Order ID → Message → Screenshot (optional) → send to group
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(func=lambda m: m.text == "🎫 Tickets")
def user_tickets(msg):
    uid = msg.from_user.id
    ensure_user(uid, msg.from_user.username or "")
    mk  = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    mk.add(KeyboardButton("⚡ Speed Up"),
           KeyboardButton("🚫 Cancel Order"),
           KeyboardButton("💰 ដាក់លុយអត់ចូល"),
           KeyboardButton("🔙 Back to Menu"))
    set_state(uid, "ticket_type")
    send_msg(msg.chat.id,
        f"{_box('🎫 TICKETS')}\n\n"
        "ជ្រើស ticket type:",
        reply_markup=mk)

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "ticket_type")
def ticket_type_select(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Back to Menu":
        clear_state(uid)
        send_msg(msg.chat.id, "🏠", reply_markup=main_menu(uid))
        return
    type_map = {
        "⚡ Speed Up":       ("speed_up",     "⚡ Speed Up"),
        "🚫 Cancel Order":   ("cancel",        "🚫 Cancel Order"),
        "💰 ដាក់លុយអត់ចូល": ("deposit_issue","💰 ដាក់លុយអត់ចូល"),
    }
    if msg.text not in type_map:
        return
    ttype, tlabel = type_map[msg.text]
    set_state(uid, "ticket_order_id", ticket_type=ttype, ticket_label=tlabel)
    send_msg(msg.chat.id,
        f"{tlabel}\n\n"
        "បញ្ចូល <b>Order ID</b> (លេខ):\n"
        "💡 សម្រាប់ deposit issue: <code>0</code>",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "ticket_order_id")
def ticket_order_id_input(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid)
        send_msg(msg.chat.id, "❌", reply_markup=main_menu(uid))
        return
    raw = msg.text.strip()
    if raw == "0":
        order_id = 0
    else:
        try:
            order_id = int(raw)
            order    = get_order(order_id)
            if not order or order[1] != uid:
                send_msg(msg.chat.id, "❌ Order not found ឬ មិនមែនរបស់អ្នក.")
                return
        except ValueError:
            send_msg(msg.chat.id, "❌ បញ្ចូលលេខ Order ID:")
            return
    set_state(uid, "ticket_message", **st, order_id=order_id)
    send_msg(msg.chat.id,
        f"{st['ticket_label']}\n\nបញ្ចូល <b>message</b>:",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "ticket_message")
def ticket_message_input(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid)
        send_msg(msg.chat.id, "❌", reply_markup=main_menu(uid))
        return
    if ticket_count_24h(uid) >= 5:
        send_msg(msg.chat.id, "❌ Ticket limit 5/24h reached.")
        return
    set_state(uid, "ticket_screenshot", **st, message=msg.text)
    send_msg(msg.chat.id,
        "📎 ភ្ជាប់ <b>screenshot</b> (optional):\n"
        "ផ្ញើរូបភាព ឬ type <code>skip</code>:",
        reply_markup=back_cancel())

@bot.message_handler(content_types=["photo"],
    func=lambda m: get_state(m.from_user.id).get("step") == "ticket_screenshot")
def ticket_screenshot_photo(msg):
    _finalize_ticket(msg.from_user.id, get_state(msg.from_user.id),
                     screenshot=msg.photo[-1].file_id)

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "ticket_screenshot")
def ticket_screenshot_skip(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid)
        send_msg(msg.chat.id, "❌", reply_markup=main_menu(uid))
        return
    if msg.text.lower() == "skip":
        _finalize_ticket(uid, st)
    else:
        send_msg(msg.chat.id,
            "ផ្ញើរូបភាព ឬ type <code>skip</code>:")

def _finalize_ticket(uid, st, screenshot=""):
    save_ticket(uid, st["order_id"], st["ticket_type"],
                st["message"], screenshot)
    oid_str = f"#{st['order_id']}" if st["order_id"] != 0 else "Deposit"
    send_msg(uid,
        f"✅ <b>Ticket Submitted!</b>\n\n"
        f"🎫 Type: <b>{st['ticket_label']}</b>\n"
        f"🆔 Order: {oid_str}",
        reply_markup=main_menu(uid))
    ticket_text = (
        f"🎫 <b>Ticket — {_h(st['ticket_label'])}</b>\n\n"
        f"👤 UID: <code>{uid}</code>\n"
        f"🆔 Order: {oid_str}\n"
        f"📝 {_h(st['message'])}"
    )
    send_group("ticket_group_id", ticket_text, photo_id=screenshot)
    clear_state(uid)


# ═══════════════════════════════════════════════════════════════════════
#  USER — HOW TO BUY
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(func=lambda m: m.text == "📖 How to Buy")
def user_how_to_buy(msg):
    video = get_setting("how_to_buy_video", "")
    if not video:
        send_msg(msg.chat.id,
            "📖 <b>How to Buy</b>\n\nAdmin មិនទាន់ upload tutorial.")
        return
    try:
        if video.startswith("http"):
            send_msg(msg.chat.id,
                f"📖 <b>How to Buy</b>\n\n🎬 Tutorial:\n{video}")
        else:
            bot.send_video(msg.chat.id, video,
                           caption="📖 How to Buy Tutorial")
    except Exception:
        send_msg(msg.chat.id, f"📖 <b>How to Buy</b>\n🎬 {video}")


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — VIEW SERVICES
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "📂 View Services" and m.from_user.id in ADMIN_IDS)
def admin_view_services(msg):
    text = f"{_box('📂 PLATFORMS & SERVICES')}\n\n"
    for plat in get_all_platforms():
        pd   = PLATFORMS.get(plat, {})
        name = pd.get("name", plat.capitalize())
        text += f"<b>{_h(name)}</b>\n"
        for skey, sname in get_services_for_platform(plat):
            pid  = get_provider_id(plat, skey)
            pkgs = get_packages(plat, skey)
            text += (
                f"  • {_h(sname)}\n"
                f"    ID: <code>{pid or '⚠️ NOT SET'}</code>"
                f" | {len(pkgs)} packages\n"
            )
        text += "\n"
    if len(text) > 4000:
        text = text[:3900] + "\n...(truncated)"
    send_msg(msg.chat.id, text, reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — ADD PLATFORM
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "➕ Add Platform" and m.from_user.id in ADMIN_IDS)
def admin_add_platform_start(msg):
    set_state(msg.from_user.id, "adm_add_platform")
    send_msg(msg.chat.id,
        f"{_box('➕ ADD PLATFORM')}\n\n"
        "Enter <b>Platform Name</b> (e.g. YouTube, Twitter):",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_add_platform"
                   and m.from_user.id in ADMIN_IDS)
def admin_add_platform_input(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid)
        send_msg(msg.chat.id, "❌", reply_markup=admin_menu())
        return
    display = msg.text.strip()
    key     = re.sub(r"[^a-z0-9_]", "_", display.lower())
    PLATFORMS[key] = {"name": display, "emoji": "📱", "services": {}}
    clear_state(uid)
    send_msg(msg.chat.id,
        f"✅ Platform <b>{_h(display)}</b> added!\n"
        f"Key: <code>{key}</code>",
        reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — DELETE PLATFORM
#  Flow: Select Platform → Confirm (inline) → Delete from memory + DB
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "🗑️ Del Platform" and m.from_user.id in ADMIN_IDS)
def admin_del_platform_start(msg):
    set_state(msg.from_user.id, "adm_del_platform")
    send_msg(msg.chat.id,
        f"{_box('🗑️ DELETE PLATFORM')}\n\n"
        "⚠️ Deletes the platform and <b>ALL</b> its services.\n\n"
        "Select platform:",
        reply_markup=_admin_platform_kb())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_del_platform"
                   and m.from_user.id in ADMIN_IDS)
def admin_del_platform_input(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if msg.text not in _valid_platform_names():
        send_msg(msg.chat.id, "❌ Please select from list."); return
    display  = msg.text
    plat_key = _resolve_platform(display)
    set_state(uid, "adm_del_platform_confirm",
              platform=plat_key, platform_display=display)
    mk = InlineKeyboardMarkup()
    mk.row(
        InlineKeyboardButton("✅ Yes, Delete",
            callback_data=_enc("DELPLT", plat_key)),
        InlineKeyboardButton("❌ Cancel",
            callback_data="adm_delplt_cancel"),
    )
    send_msg(msg.chat.id,
        f"⚠️ Delete platform <b>{_h(display)}</b> and ALL its services?\n\n"
        "This cannot be undone.",
        reply_markup=mk)

@bot.callback_query_handler(func=lambda c: c.data == "adm_delplt_cancel")
def cb_delplt_cancel(call):
    bot.answer_callback_query(call.id)
    uid = call.from_user.id
    clear_state(uid)
    _try_delete(call.message)
    send_msg(call.message.chat.id, "❌ Cancelled.", reply_markup=admin_menu())

@bot.callback_query_handler(func=lambda c: c.data.startswith("DELPLT:"))
def cb_delplt_confirm(call):
    val = _dec(call.data, "DELPLT")
    if not val:
        bot.answer_callback_query(call.id); return
    uid      = call.from_user.id
    plat_key = val
    display  = PLATFORMS.get(plat_key, {}).get("name", plat_key)
    # Remove from in-memory dict
    PLATFORMS.pop(plat_key, None)
    # Remove from DB
    with _db() as conn:
        conn.execute("DELETE FROM service_config WHERE platform=?",   (plat_key,))
        conn.execute("DELETE FROM service_packages WHERE platform=?", (plat_key,))
    # Purge in-memory caches
    for cache in (_pkg_cache, _pid_cache):
        for k in [k for k in cache if k.startswith(f"{plat_key}:")]:
            cache.pop(k, None)
    bot.answer_callback_query(call.id, "🗑️ Deleted")
    clear_state(uid)
    _try_delete(call.message)
    send_msg(call.message.chat.id,
        f"✅ Platform <b>{_h(display)}</b> and all its services deleted.",
        reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — ADD SERVICE
#  Flow: Select Platform → Enter Provider ID → Enter Name
# ═══════════════════════════════════════════════════════════════════════

def _admin_platform_kb():
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    for plat in get_all_platforms():
        pd   = PLATFORMS.get(plat, {})
        name = pd.get("name", plat.capitalize())
        mk.add(KeyboardButton(name))
    mk.add(KeyboardButton("🔙 Cancel"))
    return mk

def _valid_platform_names() -> set:
    return {PLATFORMS.get(p, {}).get("name", p.capitalize()) for p in get_all_platforms()}

def _resolve_platform(display: str) -> str:
    """Map a display name (with or without emoji) back to a platform key."""
    for k, v in PLATFORMS.items():
        full_name = v.get("name", k.capitalize())
        if full_name == display:
            return k
        # Also match if caller already stripped the emoji prefix
        bare = _strip_btn(full_name)
        if bare == display:
            return k
    return re.sub(r"[^a-z0-9_]", "_", display.lower())

@bot.message_handler(
    func=lambda m: m.text == "📦 Add Service" and m.from_user.id in ADMIN_IDS)
def admin_add_svc_start(msg):
    set_state(msg.from_user.id, "adm_add_svc_platform")
    send_msg(msg.chat.id,
        f"{_box('📦 ADD SERVICE')}\n\nSelect platform:",
        reply_markup=_admin_platform_kb())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_add_svc_platform"
                   and m.from_user.id in ADMIN_IDS)
def admin_add_svc_platform(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if msg.text not in _valid_platform_names():
        send_msg(msg.chat.id, "❌ Please select from list."); return
    display = msg.text
    key     = _resolve_platform(display)
    set_state(uid, "adm_add_svc_id", platform=key, platform_display=display)
    send_msg(msg.chat.id,
        f"Platform: <b>{_h(display)}</b>\n\n"
        "Enter <b>Provider Service ID</b>:",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_add_svc_id"
                   and m.from_user.id in ADMIN_IDS)
def admin_add_svc_id(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    set_state(uid, "adm_add_svc_name", **st, provider_id=msg.text.strip())
    send_msg(msg.chat.id,
        f"Provider ID: <code>{msg.text.strip()}</code>\n\n"
        "Enter <b>Service Name</b>:",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_add_svc_name"
                   and m.from_user.id in ADMIN_IDS)
def admin_add_svc_name(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    sname = msg.text.strip()
    skey  = re.sub(r"[^a-z0-9_]", "_", sname.lower())
    save_service_config(st["platform"], skey, st["provider_id"], sname)
    if st["platform"] in PLATFORMS:
        PLATFORMS[st["platform"]]["services"][skey] = {
            "name": sname, "need_link": True, "need_username": False,
            "need_comment": False, "multi_comment": False,
            "reaction_types": [], "packages": [],
        }
    clear_state(uid)
    send_msg(msg.chat.id,
        f"✅ Service <b>{_h(sname)}</b> added!\n"
        f"Platform: {_h(st['platform_display'])}\n"
        f"Provider ID: <code>{st['provider_id']}</code>",
        reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — SET PROVIDER ID
#  Flow: Platform → Service list → Enter new ID
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "🔗 Set Provider ID" and m.from_user.id in ADMIN_IDS)
def admin_pid_start(msg):
    set_state(msg.from_user.id, "adm_pid_platform")
    send_msg(msg.chat.id,
        f"{_box('🔗 SET PROVIDER ID')}\n\nSelect platform:",
        reply_markup=_admin_platform_kb())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_pid_platform"
                   and m.from_user.id in ADMIN_IDS)
def admin_pid_platform(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if msg.text not in _valid_platform_names():
        send_msg(msg.chat.id, "❌ Please select from list."); return
    display  = msg.text
    plat_key = _resolve_platform(display)
    svcs     = get_services_for_platform(plat_key)
    if not svcs:
        send_msg(msg.chat.id, f"❌ No services for {display}."); return
    mk = ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
    for skey, sname in svcs:
        cur = get_provider_id(plat_key, skey)
        cur_label = cur if cur else "—"
        mk.add(KeyboardButton(f"📦 {sname} [{cur_label}]"))
    mk.add(KeyboardButton("🔙 Cancel"))
    # Store skey→sname map in state so parser doesn't rely on button text slicing
    svc_map = {sname: skey for skey, sname in svcs}
    set_state(uid, "adm_pid_service", platform=plat_key, platform_display=display,
              svc_map=svc_map)
    send_msg(msg.chat.id,
        f"<b>{_h(display)}</b>\n\nSelect service:",
        reply_markup=mk)

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_pid_service"
                   and m.from_user.id in ADMIN_IDS)
def admin_pid_service(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if not msg.text.startswith("📦 "):
        send_msg(msg.chat.id, "❌ Please select from list."); return

    # Strip '📦 ' prefix and ' [current_id]' suffix robustly
    raw = _strip_svc_btn(msg.text)

    # Look up skey via saved map first, then fall back to name scan
    svc_map: dict = st.get("svc_map", {})
    skey  = svc_map.get(raw)
    sname = raw
    if not skey:
        for k, n in get_services_for_platform(st["platform"]):
            if n == raw:
                skey = k; break
    if not skey:
        send_msg(msg.chat.id, "❌ Service not found. Please tap a button from the list."); return

    # Branch: combo service needs 2 IDs
    if skey in COMBO_SERVICES:
        cur_like = get_provider_id(st["platform"], skey)
        cur_view = get_provider_id2(st["platform"], skey)
        set_state(uid, "adm_pid_like",
                  platform=st["platform"], service_key=skey, service_name=sname)
        send_msg(msg.chat.id,
            f"🔗 <b>{_h(sname)}</b> — Combo Service\n\n"
            f"👍 Current Like ID: <code>{cur_like or '—'}</code>\n"
            f"👀 Current View ID: <code>{cur_view or '—'}</code>\n\n"
            "👍 Enter <b>Provider ID for TikTok Likes</b>:",
            reply_markup=back_cancel())
    else:
        cur = get_provider_id(st["platform"], skey)
        set_state(uid, "adm_pid_enter",
                  platform=st["platform"], service_key=skey, service_name=sname)
        send_msg(msg.chat.id,
            f"<b>{_h(sname)}</b>\n"
            f"Current ID: <code>{cur or '—'}</code>\n\n"
            "Enter <b>new Provider ID</b>:",
            reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_pid_enter"
                   and m.from_user.id in ADMIN_IDS)
def admin_pid_enter(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text in ("🔙 Cancel", "🔙 Back"):
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    new_id = msg.text.strip()
    if not new_id or len(new_id) > 50:
        send_msg(msg.chat.id, "❌ Invalid ID. Enter a valid provider service ID (max 50 chars):"); return
    try:
        update_provider_id(st["platform"], st["service_key"], new_id)
        clear_state(uid)
        send_msg(msg.chat.id,
            f"✅ <b>{_h(st['service_name'])}</b>\n"
            f"Provider ID set: <code>{new_id}</code>",
            reply_markup=admin_menu())
    except Exception as e:
        log.error(f"admin_pid_enter: {e}")
        clear_state(uid)
        send_msg(msg.chat.id,
            f"❌ <b>Save failed:</b> <code>{_h(str(e))}</code>",
            reply_markup=admin_menu())


# ── Set Provider ID — Combo step 1: Like ID ────────────────────

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_pid_like"
                   and m.from_user.id in ADMIN_IDS)
def admin_pid_like(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text in ("🔙 Cancel", "🔙 Back"):
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    pid_like = msg.text.strip()
    if not pid_like.isdigit() or len(pid_like) > 20:
        send_msg(msg.chat.id, "❌ Invalid ID. Enter a numeric Provider ID (e.g. 12345):")
        return
    set_state(uid, "adm_pid_view",
              platform=st["platform"], service_key=st["service_key"],
              service_name=st["service_name"], pid_like=pid_like)
    send_msg(msg.chat.id,
        f"👍 Like ID saved: <code>{pid_like}</code>\n\n"
        f"👀 Enter <b>Provider ID for TikTok Views</b>:",
        reply_markup=back_cancel())


# ── Set Provider ID — Combo step 2: View ID ────────────────────

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_pid_view"
                   and m.from_user.id in ADMIN_IDS)
def admin_pid_view(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text in ("🔙 Cancel", "🔙 Back"):
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    pid_view = msg.text.strip()
    if not pid_view.isdigit() or len(pid_view) > 20:
        send_msg(msg.chat.id, "❌ Invalid ID. Enter a numeric Provider ID (e.g. 67890):")
        return
    try:
        update_provider_id_combo(
            st["platform"], st["service_key"],
            st["pid_like"], pid_view)
        clear_state(uid)
        send_msg(msg.chat.id,
            f"✅ <b>{_h(st['service_name'])}</b> — Combo IDs saved!\n\n"
            f"👍 Likes ID: <code>{st['pid_like']}</code>\n"
            f"👀 Views ID: <code>{pid_view}</code>",
            reply_markup=admin_menu())
    except Exception as e:
        log.error(f"admin_pid_view combo: {e}")
        clear_state(uid)
        send_msg(msg.chat.id,
            f"❌ Save failed: <code>{_h(str(e))}</code>",
            reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — EDIT PACKAGES
#  Flow: Platform → Service → View packages (inline buttons)
#        → tap package → Edit / Delete
#        → ➕ Add Package
#  Format: "qty price [desc]"   e.g.  "1000 0.35 1K Likes"
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "✏️ Edit Packages" and m.from_user.id in ADMIN_IDS)
def admin_epkg_start(msg):
    set_state(msg.from_user.id, "adm_epkg_platform")
    send_msg(msg.chat.id,
        f"{_box('✏️ EDIT PACKAGES')}\n\nSelect platform:",
        reply_markup=_admin_platform_kb())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_epkg_platform"
                   and m.from_user.id in ADMIN_IDS)
def admin_epkg_platform(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if msg.text not in _valid_platform_names():
        send_msg(msg.chat.id, "❌ Please select from list."); return
    display  = msg.text
    plat_key = _resolve_platform(display)
    svcs     = get_services_for_platform(plat_key)
    if not svcs:
        send_msg(msg.chat.id, f"❌ No services for {display}."); return
    mk = ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
    for _, sname in svcs:
        mk.add(KeyboardButton(f"📦 {sname}"))
    mk.add(KeyboardButton("🔙 Cancel"))
    set_state(uid, "adm_epkg_service", platform=plat_key, platform_display=display)
    send_msg(msg.chat.id,
        f"<b>{_h(display)}</b>\n\nSelect service to edit:",
        reply_markup=mk)

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_epkg_service"
                   and m.from_user.id in ADMIN_IDS)
def admin_epkg_service(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text in ("🔙 Cancel", "🔙 Back"):
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if not msg.text.startswith("📦 "):
        send_msg(msg.chat.id, "❌ Please select from list."); return
    sname_input = _strip_svc_btn(msg.text)
    skey = None
    for k, n in get_services_for_platform(st["platform"]):
        if n == sname_input:
            skey = k; break
    if not skey:
        send_msg(msg.chat.id, "❌ Service not found."); return
    _admin_show_pkg_editor(msg.chat.id, uid, st["platform"], skey)

def _admin_show_pkg_editor(chat_id, uid, platform: str, skey: str):
    """Show current packages as interactive inline keyboard."""
    sname = get_service_name(platform, skey)
    pkgs  = get_packages(platform, skey)
    total = len(pkgs)
    set_state(uid, "adm_epkg_view", platform=platform,
              service_key=skey, service_name=sname)

    # Build preview text
    if pkgs:
        lines = [f"📦 <b>{_h(sname)}</b>\n"]
        for idx, pkg in enumerate(pkgs):
            qty, price, desc = pkg[0], pkg[1], pkg[2] if len(pkg) > 2 else ""
            tier  = _pkg_tier(idx, total)
            label = desc if desc else _fmt_qty(qty)
            lines.append(f"{tier} {label} — <b>${price:.2f}</b>")
        preview = "\n".join(lines)
    else:
        preview = f"📦 <b>{_h(sname)}</b>\n\n(No packages yet)"

    mk = InlineKeyboardMarkup(row_width=1)
    for idx, pkg in enumerate(pkgs):
        qty, price, desc = pkg[0], pkg[1], pkg[2] if len(pkg) > 2 else ""
        tier  = _pkg_tier(idx, total)
        label = desc if desc else _fmt_qty(qty)
        mk.add(InlineKeyboardButton(
            f"✏️ {tier} {label} — ${price:.2f}",
            callback_data=_enc("EPK", f"{platform}|{skey}|{qty}|{price}")))
    mk.row(
        InlineKeyboardButton(
            "➕ Add Package",
            callback_data=_enc("EPK", f"{platform}|{skey}|ADD|ADD")),
        InlineKeyboardButton(
            "🗑️ Clear All",
            callback_data=_enc("EPK", f"{platform}|{skey}|CLEAR|CLEAR")),
    )
    mk.row(InlineKeyboardButton("🔙 Back", callback_data="adm_epkg_back"))
    send_msg(chat_id,
        f"{preview}\n\n"
        "✏️ Tap package to edit/delete\n"
        "➕ Add Package format: <code>qty price [desc]</code>\n"
        "Example: <code>1000 0.35 1K Likes</code>",
        reply_markup=mk)

@bot.callback_query_handler(func=lambda c: c.data == "adm_epkg_back")
def cb_epkg_back(call):
    bot.answer_callback_query(call.id)
    uid = call.from_user.id
    clear_state(uid)
    _try_delete(call.message)
    send_msg(call.message.chat.id, "Admin:", reply_markup=admin_menu())

@bot.callback_query_handler(func=lambda c: c.data.startswith("EPK:"))
def cb_epkg_action(call):
    val = _dec(call.data, "EPK")
    if not val:
        bot.answer_callback_query(call.id); return
    uid      = call.from_user.id
    parts    = val.split("|")
    platform = parts[0]; skey = parts[1]
    action   = parts[2]; action2 = parts[3]

    if action == "CLEAR":
        bot.answer_callback_query(call.id, "🗑️ Cleared")
        save_packages(platform, skey, [])
        _try_delete(call.message)
        _admin_show_pkg_editor(call.message.chat.id, uid, platform, skey)
        return

    if action == "ADD":
        bot.answer_callback_query(call.id)
        sname = get_service_name(platform, skey)
        set_state(uid, "adm_epkg_add",
                  platform=platform, service_key=skey, service_name=sname)
        _try_delete(call.message)
        send_msg(call.message.chat.id,
            f"➕ <b>Add Package — {_h(sname)}</b>\n\n"
            "Format: <code>qty price [desc]</code>\n\n"
            "ឧទាហរណ៍:\n"
            "<code>100 0.03</code>\n"
            "<code>1000 0.35 1K Likes</code>",
            reply_markup=back_cancel())
        return

    # Edit existing package
    bot.answer_callback_query(call.id)
    qty   = int(action)
    price = float(action2)
    pkgs  = get_packages(platform, skey)
    desc  = next((p[2] for p in pkgs if p[0] == qty), "")
    sname = get_service_name(platform, skey)
    set_state(uid, "adm_epkg_edit",
              platform=platform, service_key=skey,
              edit_qty=qty, service_name=sname)
    _try_delete(call.message)
    mk = InlineKeyboardMarkup()
    mk.row(InlineKeyboardButton(
        "🗑️ Delete this package",
        callback_data=_enc("EPKDEL", f"{platform}|{skey}|{qty}")))
    send_msg(call.message.chat.id,
        f"✏️ <b>Edit Package — {_h(sname)}</b>\n\n"
        f"Current: <b>{_fmt_qty(qty)} — ${price:.2f}</b>"
        + (f" ({desc})" if desc else "") + "\n\n"
        "Enter new <code>qty price [desc]</code>:\n"
        "ឧទាហរណ៍: <code>100 0.05 100 Likes</code>",
        reply_markup=mk)

@bot.callback_query_handler(func=lambda c: c.data.startswith("EPKDEL:"))
def cb_epk_delete(call):
    val = _dec(call.data, "EPKDEL")
    if not val:
        bot.answer_callback_query(call.id); return
    uid = call.from_user.id
    platform, skey, qty_str = val.split("|")
    delete_package(platform, skey, int(qty_str))
    bot.answer_callback_query(call.id, "🗑️ Deleted")
    clear_state(uid)
    _try_delete(call.message)
    _admin_show_pkg_editor(call.message.chat.id, uid, platform, skey)

def _parse_pkg_line(line: str) -> Optional[Tuple]:
    m = re.match(r"^(\d+)\s+(\d+(?:\.\d+)?)(?:\s+(.+))?$", line.strip())
    if not m:
        return None
    qty   = int(m.group(1))
    price = float(m.group(2))
    desc  = m.group(3).strip() if m.group(3) else ""
    return qty, price, desc

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_epkg_edit"
                   and m.from_user.id in ADMIN_IDS)
def admin_epkg_edit_input(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    parsed = _parse_pkg_line(msg.text)
    if not parsed:
        send_msg(msg.chat.id,
            "❌ Format: <code>qty price [desc]</code>\n"
            "ឧទាហរណ៍: <code>100 0.05</code>"); return
    new_qty, new_price, new_desc = parsed
    pkgs = [p for p in get_packages(st["platform"], st["service_key"])
            if p[0] != st["edit_qty"]]
    pkgs.append((new_qty, new_price, new_desc))
    pkgs.sort(key=lambda x: x[0])
    save_packages(st["platform"], st["service_key"], pkgs)
    clear_state(uid)
    send_msg(msg.chat.id,
        f"✅ Updated: {_fmt_qty(new_qty)} — ${new_price:.2f}"
        + (f" ({new_desc})" if new_desc else ""),
        reply_markup=admin_menu())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_epkg_add"
                   and m.from_user.id in ADMIN_IDS)
def admin_epkg_add_input(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    parsed = _parse_pkg_line(msg.text)
    if not parsed:
        send_msg(msg.chat.id,
            "❌ Format: <code>qty price [desc]</code>\n"
            "ឧទាហរណ៍: <code>100 0.03 100 Likes</code>"); return
    qty, price, desc = parsed
    pkgs = [p for p in get_packages(st["platform"], st["service_key"])
            if p[0] != qty]
    pkgs.append((qty, price, desc))
    pkgs.sort(key=lambda x: x[0])
    save_packages(st["platform"], st["service_key"], pkgs)
    clear_state(uid)
    send_msg(msg.chat.id,
        f"✅ Added: {_fmt_qty(qty)} — ${price:.2f}"
        + (f" ({desc})" if desc else ""),
        reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — EDIT PRICES
#  Flow: Platform → Service → Inline package list → Enter new price only
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "💲 Edit Prices" and m.from_user.id in ADMIN_IDS)
def admin_editprice_start(msg):
    set_state(msg.from_user.id, "adm_eprice_platform")
    send_msg(msg.chat.id,
        f"{_box('💲 EDIT PRICES')}\n\nSelect platform:",
        reply_markup=_admin_platform_kb())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_eprice_platform"
                   and m.from_user.id in ADMIN_IDS)
def admin_editprice_platform(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if msg.text not in _valid_platform_names():
        send_msg(msg.chat.id, "❌ Please select from list."); return
    display  = msg.text
    plat_key = _resolve_platform(display)
    svcs     = get_services_for_platform(plat_key)
    if not svcs:
        send_msg(msg.chat.id, f"❌ No services for {display}."); return
    mk = ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
    for _, sname in svcs:
        mk.add(KeyboardButton(f"📦 {sname}"))
    mk.add(KeyboardButton("🔙 Cancel"))
    set_state(uid, "adm_eprice_service", platform=plat_key, platform_display=display)
    send_msg(msg.chat.id,
        f"<b>{_h(display)}</b>\n\nSelect service:",
        reply_markup=mk)

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_eprice_service"
                   and m.from_user.id in ADMIN_IDS)
def admin_editprice_service(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text in ("🔙 Cancel", "🔙 Back"):
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if not msg.text.startswith("📦 "):
        send_msg(msg.chat.id, "❌ Please select from list."); return
    sname_input = _strip_svc_btn(msg.text)
    skey = None
    for k, n in get_services_for_platform(st["platform"]):
        if n == sname_input:
            skey = k; break
    if not skey:
        send_msg(msg.chat.id, "❌ Service not found."); return
    _admin_show_price_editor(msg.chat.id, uid, st["platform"], skey)

def _admin_show_price_editor(chat_id, uid, platform: str, skey: str):
    """Show package prices as inline buttons — tap to update price only."""
    sname = get_service_name(platform, skey)
    pkgs  = get_packages(platform, skey)
    if not pkgs:
        send_msg(chat_id,
            f"❌ No packages for <b>{_h(sname)}</b>.",
            reply_markup=admin_menu()); return
    total = len(pkgs)
    set_state(uid, "adm_eprice_view", platform=platform,
              service_key=skey, service_name=sname)
    lines = [f"💲 <b>{_h(sname)}</b>\n"]
    mk    = InlineKeyboardMarkup(row_width=1)
    for idx, pkg in enumerate(pkgs):
        qty, price, desc = pkg[0], pkg[1], (pkg[2] if len(pkg) > 2 else "")
        tier  = _pkg_tier(idx, total)
        label = desc if desc else _fmt_qty(qty)
        lines.append(f"{tier} {label} — <b>${price:.2f}</b>")
        mk.add(InlineKeyboardButton(
            f"💲 {tier} {label} — ${price:.2f}",
            callback_data=_enc("EPR", f"{platform}|{skey}|{qty}|{price}")))
    mk.row(InlineKeyboardButton("🔙 Back", callback_data="adm_eprice_back"))
    send_msg(chat_id,
        "\n".join(lines) + "\n\nTap a package to update its price.",
        reply_markup=mk)

@bot.callback_query_handler(func=lambda c: c.data == "adm_eprice_back")
def cb_eprice_back(call):
    bot.answer_callback_query(call.id)
    uid = call.from_user.id
    clear_state(uid)
    _try_delete(call.message)
    send_msg(call.message.chat.id, "Admin:", reply_markup=admin_menu())

@bot.callback_query_handler(func=lambda c: c.data.startswith("EPR:"))
def cb_eprice_action(call):
    val = _dec(call.data, "EPR")
    if not val:
        bot.answer_callback_query(call.id); return
    uid      = call.from_user.id
    parts    = val.split("|")
    platform, skey   = parts[0], parts[1]
    qty, price       = int(parts[2]), float(parts[3])
    pkgs  = get_packages(platform, skey)
    desc  = next((p[2] if len(p) > 2 else "" for p in pkgs if p[0] == qty), "")
    sname = get_service_name(platform, skey)
    bot.answer_callback_query(call.id)
    set_state(uid, "adm_eprice_input",
              platform=platform, service_key=skey,
              edit_qty=qty, service_name=sname)
    _try_delete(call.message)
    label = desc if desc else _fmt_qty(qty)
    send_msg(call.message.chat.id,
        f"💲 <b>Edit Price — {_h(sname)}</b>\n\n"
        f"Package: <b>{_h(label)}</b>\n"
        f"Current price: <b>${price:.2f}</b>\n\n"
        "Enter new price (e.g. <code>0.50</code>):",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_eprice_input"
                   and m.from_user.id in ADMIN_IDS)
def admin_eprice_input(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    try:
        new_price = float(msg.text.strip().replace(",", "."))
        if new_price <= 0:
            raise ValueError
    except ValueError:
        send_msg(msg.chat.id,
            "❌ Enter a valid price (e.g. <code>0.50</code>)"); return
    pkgs    = get_packages(st["platform"], st["service_key"])
    updated = []
    label   = _fmt_qty(st["edit_qty"])
    for p in pkgs:
        desc = p[2] if len(p) > 2 else ""
        if p[0] == st["edit_qty"]:
            label = desc if desc else _fmt_qty(p[0])
            updated.append((p[0], new_price, desc))
        else:
            updated.append(p)
    save_packages(st["platform"], st["service_key"], updated)
    clear_state(uid)
    send_msg(msg.chat.id,
        f"✅ Price updated: <b>{_h(label)}</b> → <b>${new_price:.2f}</b>",
        reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — ORDERS MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "📊 Orders Mgmt" and m.from_user.id in ADMIN_IDS)
def admin_orders_mgmt(msg):
    s  = order_stats()
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    mk.add(
        KeyboardButton(f"📋 All ({s['total']})"),
        KeyboardButton("🔄 Check All Status"),
        KeyboardButton(f"⏳ Pending ({s['pending']})"),
        KeyboardButton(f"🔄 Processing ({s['progress']})"),
        KeyboardButton(f"✅ Completed ({s['done']})"),
        KeyboardButton(f"⚠️ Partial ({s['partial']})"),
        KeyboardButton(f"❌ Canceled ({s['canceled']})"),
        KeyboardButton(f"💥 Failed ({s['failed']})"),
        KeyboardButton("🔧 Non-Working IDs"),
        KeyboardButton("🔍 Search Order"),
        KeyboardButton("🚫 Cancel Order"),
        KeyboardButton("🔙 Admin Menu"),
    )
    send_msg(msg.chat.id,
        f"{_box('📦 ORDERS')}\n\n"
        f"📦 Total:      <b>{s['total']}</b>\n"
        f"⏳ Pending:    <b>{s['pending']}</b>\n"
        f"🔄 Processing: <b>{s['progress']}</b>\n"
        f"✅ Completed:  <b>{s['done']}</b>\n"
        f"⚠️ Partial:   <b>{s['partial']}</b>\n"
        f"❌ Canceled:   <b>{s['canceled']}</b>\n"
        f"💥 Failed:     <b>{s['failed']}</b>",
        reply_markup=mk)

@bot.message_handler(
    func=lambda m: m.text == "🔧 Non-Working IDs" and m.from_user.id in ADMIN_IDS)
def admin_non_working(msg):
    rows = non_working_orders()
    if not rows:
        send_msg(msg.chat.id, "✅ No non-working orders!",
                 reply_markup=admin_menu()); return
    # Comma-separated provider IDs for copy-paste into admin website
    pids    = [str(r[2]) for r in rows if r[2]]
    id_line = ",".join(pids) if pids else "—"
    text = f"{_box('🔧 NON-WORKING ORDERS')}\n\n"
    for oid, uid, poid, sname, qty, charge, status, created in rows:
        em = _sem(status)
        text += (
            f"🆔 Bot: <b>#{oid}</b>  |  "
            f"Provider: <code>{poid or '—'}</code>  "
            f"{em} {_h(status)}\n"
        )
    text += (
        f"\n{_sep()}\n"
        f"📋 <b>Provider IDs (copy → admin website):</b>\n"
        f"<code>{id_line}</code>"
    )
    send_msg(msg.chat.id, text, reply_markup=admin_menu())

_ORDER_FILTER_MAP = {
    "📋 All":         None,
    "⏳ Pending":      ["pending"],
    "🔄 Processing":  ["in progress", "processing"],
    "✅ Completed":    ["completed", "complete"],
    "⚠️ Partial":    ["partial"],
    "❌ Canceled":     ["canceled", "cancelled"],
    "💥 Failed":       ["failed"],
}

@bot.message_handler(
    func=lambda m: _strip_count(m.text) in _ORDER_FILTER_MAP
                   and m.from_user.id in ADMIN_IDS)
def admin_filter_orders(msg):
    clean  = _strip_count(msg.text)
    filt   = _ORDER_FILTER_MAP[clean]
    rows   = all_orders(50) if filt is None else orders_by_status(filt)
    if not rows:
        send_msg(msg.chat.id, "📭 No orders.", reply_markup=admin_menu()); return
    text = f"{_box(clean)}\n\n"
    for oid, o_uid, poid, sname, qty, charge, status, created in rows:
        em = _sem(status)
        text += (
            f"🆔 <b>#{oid}</b>  {em} {_h(status)}\n"
            f"👤 <code>{o_uid}</code>\n"
            f"📦 {_h(sname[:35])}\n"
            f"🔢 {qty:,} | 💵 ${charge:.4f}\n"
            f"📊 Provider: <code>{poid or 'N/A'}</code>\n"
            f"🕐 {created}\n{_sep()}\n"
        )
    if len(text) > 4000:
        text = text[:3900] + "\n..."
    send_msg(msg.chat.id, text, reply_markup=admin_menu())

@bot.message_handler(
    func=lambda m: m.text == "🔄 Check All Status" and m.from_user.id in ADMIN_IDS)
def admin_check_all(msg):
    loader = send_msg(msg.chat.id, "⏳ Checking live status...")
    rows   = active_orders_for_sync()
    updated = 0
    for oid, poid, uid, charge, old_st in rows:
        try:
            res    = smm_check_order(poid)
            new_st = res.get("status", "")
            if new_st and new_st.lower() != old_st.lower():
                update_order_status(oid, new_st)
                updated += 1
                if new_st.lower() in ("canceled", "cancelled", "failed"):
                    add_balance(uid, charge)
                    send_msg(uid,
                        f"📢 Order <b>#{oid}</b> — {new_st}\n"
                        f"💰 Refunded: ${charge:.4f}")
        except Exception:
            pass
    _try_delete(loader)
    send_msg(msg.chat.id,
        f"✅ Checked <b>{len(rows)}</b> | Updated <b>{updated}</b>",
        reply_markup=admin_menu())

@bot.message_handler(
    func=lambda m: m.text == "🔍 Search Order" and m.from_user.id in ADMIN_IDS)
def admin_search_start(msg):
    set_state(msg.from_user.id, "adm_search")
    send_msg(msg.chat.id,
        "🔍 <b>Search Order</b>\n\n"
        "• Order ID: <code>123</code>\n"
        "• User ID:  <code>u:456789</code>\n"
        "• Provider: <code>p:9999</code>",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_search"
                   and m.from_user.id in ADMIN_IDS)
def admin_search_exec(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    term = msg.text.strip()
    clear_state(uid)
    with _db() as conn:
        if term.startswith("u:"):
            try:
                rows = conn.execute(
                    "SELECT id,user_id,provider_oid,service_name,quantity,charge_user,status,created_at "
                    "FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 20",
                    (int(term[2:]),)).fetchall()
            except Exception:
                rows = []
        elif term.startswith("p:"):
            rows = conn.execute(
                "SELECT id,user_id,provider_oid,service_name,quantity,charge_user,status,created_at "
                "FROM orders WHERE provider_oid=?", (term[2:],)).fetchall()
        else:
            try:
                rows = conn.execute(
                    "SELECT id,user_id,provider_oid,service_name,quantity,charge_user,status,created_at "
                    "FROM orders WHERE id=?", (int(term),)).fetchall()
            except Exception:
                rows = conn.execute(
                    "SELECT id,user_id,provider_oid,service_name,quantity,charge_user,status,created_at "
                    "FROM orders WHERE link LIKE ? LIMIT 20",
                    (f"%{term}%",)).fetchall()
    if not rows:
        send_msg(msg.chat.id, "❌ Not found.", reply_markup=admin_menu()); return
    text = f"🔍 <code>{_h(term)}</code>\n\n"
    for oid, o_uid, poid, sname, qty, charge, status, created in rows:
        em = _sem(status)
        text += (f"🆔 <b>#{oid}</b>  {em} {_h(status)}\n"
                 f"👤 <code>{o_uid}</code>\n"
                 f"📦 {_h(sname[:35])}\n"
                 f"🔢 {qty:,} | 💵 ${charge:.4f}\n"
                 f"📊 Provider: <code>{poid or 'N/A'}</code>\n"
                 f"🕐 {created}\n{_sep()}\n")
    if len(text) > 4000:
        text = text[:3900] + "\n..."
    send_msg(msg.chat.id, text, reply_markup=admin_menu())

@bot.message_handler(
    func=lambda m: m.text == "🚫 Cancel Order" and m.from_user.id in ADMIN_IDS)
def admin_cancel_start(msg):
    set_state(msg.from_user.id, "adm_cancel_order")
    send_msg(msg.chat.id,
        "🚫 <b>Cancel Order</b>\n\nEnter Bot <b>Order ID</b>:",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_cancel_order"
                   and m.from_user.id in ADMIN_IDS)
def admin_cancel_exec(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    try:
        oid = int(msg.text.strip())
    except ValueError:
        send_msg(msg.chat.id, "❌ Enter a valid order number:"); return
    order = get_order(oid)
    if not order:
        send_msg(msg.chat.id, f"❌ Order #{oid} not found."); return
    o_uid    = order[1]
    o_poid   = order[2]
    o_charge = order[10]  # charge_user column
    smm_cancel_order(o_poid) if o_poid else None
    add_balance(o_uid, o_charge)
    update_order_status(oid, "Canceled")
    clear_state(uid)
    send_msg(msg.chat.id,
        f"✅ Order <b>#{oid}</b> Cancelled\n"
        f"👤 UID: <code>{o_uid}</code>\n"
        f"💰 Refunded: ${o_charge:.4f}",
        reply_markup=admin_menu())
    send_msg(o_uid,
        f"📢 Order <b>#{oid}</b> cancelled by admin.\n"
        f"💰 ${o_charge:.4f} refunded.\n"
        f"💳 Balance: ${get_balance(o_uid):.4f}")


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — PAYMENT MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "💵 Payment Mgmt" and m.from_user.id in ADMIN_IDS)
def admin_payment_mgmt(msg):
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    mk.add(KeyboardButton("➕ Add Balance"),
           KeyboardButton("➖ Remove Balance"),
           KeyboardButton("🔙 Admin Menu"))
    send_msg(msg.chat.id,
        f"{_box('💵 PAYMENT MGMT')}",
        reply_markup=mk)

@bot.message_handler(
    func=lambda m: m.text in ("➕ Add Balance", "➖ Remove Balance")
                   and m.from_user.id in ADMIN_IDS)
def admin_funds_start(msg):
    uid    = msg.from_user.id
    action = "add" if msg.text == "➕ Add Balance" else "remove"
    set_state(uid, "adm_funds_uid", action=action)
    send_msg(msg.chat.id,
        f"{'➕ Add' if action=='add' else '➖ Remove'} Balance\n\n"
        "Enter <b>User ID</b>:",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_funds_uid"
                   and m.from_user.id in ADMIN_IDS)
def admin_funds_uid(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    try:
        t_uid = int(msg.text.strip())
    except ValueError:
        send_msg(msg.chat.id, "❌ Enter a valid User ID:"); return
    u = get_user(t_uid)
    info = f"\n💰 Balance: ${u[3]:.4f}" if u else "\n⚠️ Not in DB"
    set_state(uid, "adm_funds_amount", action=st["action"], target_uid=t_uid)
    send_msg(msg.chat.id,
        f"User: <code>{t_uid}</code>{info}\n\nEnter amount:",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_funds_amount"
                   and m.from_user.id in ADMIN_IDS)
def admin_funds_amount(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    try:
        amount = round(float(msg.text.strip()), 4)
        if amount <= 0: raise ValueError
    except ValueError:
        send_msg(msg.chat.id, "❌ Enter a positive number:"); return
    if st["action"] == "add":
        add_balance(st["target_uid"], amount); label = "Added"
    else:
        remove_balance(st["target_uid"], amount); label = "Removed"
    new_bal = get_balance(st["target_uid"])
    clear_state(uid)
    send_msg(msg.chat.id,
        f"✅ {label} ${amount:.4f}\n"
        f"👤 <code>{st['target_uid']}</code>\n"
        f"💰 New balance: ${new_bal:.4f}",
        reply_markup=admin_menu())
    send_msg(st["target_uid"],
        f"💰 Balance {'Added' if st['action']=='add' else 'Adjusted'}: "
        f"${amount:.4f}\n💳 New: ${new_bal:.4f}")


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — BROADCAST
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "📢 Broadcast" and m.from_user.id in ADMIN_IDS)
def admin_broadcast_start(msg):
    set_state(msg.from_user.id, "adm_broadcast")
    send_msg(msg.chat.id, "📢 Enter message to broadcast:", reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_broadcast"
                   and m.from_user.id in ADMIN_IDS)
def admin_broadcast_send(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    clear_state(uid)
    uids  = all_user_ids()
    sent  = failed = 0
    for u in uids:
        try:
            bot.send_message(u, f"📢 <b>Announcement</b>\n\n{msg.text}",
                             parse_mode="HTML")
            sent += 1
        except Exception:
            failed += 1
    send_msg(msg.chat.id,
        f"📢 Done! ✅ {sent} | ❌ {failed}",
        reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — SETUP VIDEO
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "🎬 Setup Video" and m.from_user.id in ADMIN_IDS)
def admin_setup_video(msg):
    cur = get_setting("how_to_buy_video") or "—"
    set_state(msg.from_user.id, "adm_video")
    send_msg(msg.chat.id,
        f"🎬 <b>Setup Tutorial Video</b>\n\n"
        f"Current: <code>{_h(cur[:80])}</code>\n\n"
        "Send a <b>video file</b> or paste a <b>URL</b>:",
        reply_markup=back_cancel())

@bot.message_handler(content_types=["video"],
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_video"
                   and m.from_user.id in ADMIN_IDS)
def admin_video_file(msg):
    uid = msg.from_user.id
    set_setting("how_to_buy_video", msg.video.file_id)
    clear_state(uid)
    send_msg(msg.chat.id, "✅ Video saved!", reply_markup=admin_menu())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_video"
                   and m.from_user.id in ADMIN_IDS)
def admin_video_url(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    set_setting("how_to_buy_video", msg.text.strip())
    clear_state(uid)
    send_msg(msg.chat.id,
        f"✅ Video URL saved:\n<code>{_h(msg.text.strip()[:100])}</code>",
        reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — WELCOME MESSAGE
#  Supports HTML tags + {name} placeholder (replaced with user's name)
# ═══════════════════════════════════════════════════════════════════════

_WELCOME_HELP = (
    "💬 <b>Edit Welcome Message</b>\n\n"
    "ដំណើរការ HTML tags: <code>&lt;b&gt;</code> <code>&lt;i&gt;</code> "
    "<code>&lt;code&gt;</code> <code>&lt;a href=...&gt;</code>\n\n"
    "Placeholder:\n"
    "  <code>{name}</code> — ត្រូវបានជំនួសដោយឈ្មោះ user\n\n"
    "ឧទាហរណ៍:\n"
    "<code>👋 សូមស្វាគមន៍ {name}!\n\n"
    "🛒 ជ្រើសសេវាកម្មខាងក្រោម:</code>\n\n"
    "ផ្ញើ <code>reset</code> ដើម្បីប្រើ message ដើម."
)

@bot.message_handler(
    func=lambda m: m.text == "💬 Welcome Msg" and m.from_user.id in ADMIN_IDS)
def admin_welcome_start(msg):
    uid = msg.from_user.id
    cur = get_setting("welcome_message", "").strip()
    cur_preview = f"\n\n📄 <b>Current:</b>\n{cur[:300]}" if cur else "\n\n📄 <i>(Default message in use)</i>"
    set_state(uid, "adm_welcome")
    send_msg(msg.chat.id,
        _WELCOME_HELP + cur_preview,
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_welcome"
                   and m.from_user.id in ADMIN_IDS)
def admin_welcome_input(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid)
        send_msg(msg.chat.id, "❌", reply_markup=admin_menu())
        return
    if msg.text.strip().lower() == "reset":
        set_setting("welcome_message", "")
        clear_state(uid)
        send_msg(msg.chat.id, "✅ Welcome message reset to default.", reply_markup=admin_menu())
        return
    new_msg = msg.text.strip()
    set_setting("welcome_message", new_msg)
    clear_state(uid)
    # Preview how it will look
    preview = new_msg.replace("{name}", "<b>UserName</b>")
    send_msg(msg.chat.id,
        f"✅ <b>Welcome message saved!</b>\n\n"
        f"👁 Preview:\n{_sep()}\n{preview}\n{_sep()}",
        reply_markup=admin_menu())

@bot.message_handler(
    func=lambda m: m.text == "⚙️ Settings" and m.from_user.id in ADMIN_IDS)
def admin_settings(msg):
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    mk.add(KeyboardButton("🔑 Set API Key"),
           KeyboardButton("💳 Set Payment API"),
           KeyboardButton("📢 Set Group Notifications"),
           KeyboardButton("🔙 Admin Menu"))
    ak = get_setting("smm_api_key",      SMM_API_KEY)
    au = SMM_API_URL  # locked
    pk = get_setting("payment_api_key",  PAYMENT_API_KEY)
    pu = get_setting("payment_base_url", PAYMENT_BASE_URL)
    dg = get_setting("deposit_group_id", "0")
    og = get_setting("order_group_id",   "0")
    tg = get_setting("ticket_group_id",  "0")
    send_msg(msg.chat.id,
        f"{_box('⚙️ SETTINGS')}\n\n"
        f"🔑 SMM Key: <code>{_h(ak[:20])}...</code>\n"
        f"🌐 SMM URL: <code>{_h(au)}</code> 🔒\n\n"
        f"💳 Pay Key: <code>{_h(pk[:20])}...</code>\n"
        f"🔗 Pay URL: <code>{_h(pu)}</code>\n\n"
        f"💰 Deposit Group: <code>{dg}</code>\n"
        f"📦 Order Group:   <code>{og}</code>\n"
        f"🎫 Ticket Group:  <code>{tg}</code>",
        reply_markup=mk)

# ── Set SMM API URL & Key (combined flow) ─────────────────────────────

@bot.message_handler(
    func=lambda m: m.text == "🔑 Set API Key" and m.from_user.id in ADMIN_IDS)
def admin_api_url_start(msg):
    # URL is locked to SMM_API_URL; only key is configurable
    set_state(msg.from_user.id, "adm_api_key")
    cur = get_setting("smm_api_key", SMM_API_KEY)
    send_msg(msg.chat.id,
        f"🔑 <b>Set SMM API Key</b>\n\n"
        f"🌐 URL: <code>{SMM_API_URL}</code> 🔒\n"
        f"Current key: <code>{_h(cur[:20])}...</code>\n\n"
        "Enter new key (or <code>skip</code>):",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_api_key"
                   and m.from_user.id in ADMIN_IDS)
def admin_api_key_input(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if msg.text.lower() != "skip":
        key = msg.text.strip()
        if key.lower().startswith("http"):
            send_msg(msg.chat.id,
                "❌ <b>Invalid API key.</b>\n\n"
                "Enter your <b>API key</b>, not a URL.\n"
                f"SMM URL is locked to: <code>{SMM_API_URL}</code> 🔒")
            return
        set_setting("smm_api_key", key)
    clear_state(uid)
    send_msg(msg.chat.id, "✅ SMM API key updated!", reply_markup=admin_menu())

# ── Set Payment API ────────────────────────────────────────────────────

@bot.message_handler(
    func=lambda m: m.text == "💳 Set Payment API" and m.from_user.id in ADMIN_IDS)
def admin_pay_url_start(msg):
    cur = get_setting("payment_base_url", PAYMENT_BASE_URL)
    set_state(msg.from_user.id, "adm_pay_url")
    send_msg(msg.chat.id,
        f"💳 <b>Payment Base URL</b>\n\n"
        f"Current: <code>{_h(cur)}</code>\n\n"
        f"Default: <code>https://payway.sktopupstore.com</code>\n\n"
        "Enter new URL (or <code>skip</code>):",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_pay_url"
                   and m.from_user.id in ADMIN_IDS)
def admin_pay_url_input(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if msg.text.lower() != "skip":
        set_setting("payment_base_url", msg.text.strip())
    set_state(uid, "adm_pay_key")
    cur = get_setting("payment_api_key", PAYMENT_API_KEY)
    send_msg(msg.chat.id,
        f"💳 <b>Payment API Key</b>\n\n"
        f"Current: <code>{_h(cur[:20])}...</code>\n\n"
        "Enter new key (or <code>skip</code>):",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_pay_key"
                   and m.from_user.id in ADMIN_IDS)
def admin_pay_key_input(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    if msg.text.lower() != "skip":
        set_setting("payment_api_key", msg.text.strip())
    clear_state(uid)
    send_msg(msg.chat.id, "✅ Payment API updated!", reply_markup=admin_menu())

# ── Set Group Notifications ────────────────────────────────────────────

@bot.message_handler(
    func=lambda m: m.text == "📢 Set Group Notifications"
                   and m.from_user.id in ADMIN_IDS)
def admin_groups_start(msg):
    mk = ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
    mk.add(KeyboardButton("💰 Deposit Group"),
           KeyboardButton("📦 Order Group"),
           KeyboardButton("🎫 Ticket Group"),
           KeyboardButton("🔙 Admin Menu"))
    set_state(msg.from_user.id, "adm_grp_type")
    d = get_setting("deposit_group_id", "0")
    o = get_setting("order_group_id",   "0")
    t = get_setting("ticket_group_id",  "0")
    send_msg(msg.chat.id,
        f"📢 <b>Group Notifications</b>\n\n"
        f"💰 Deposit: <code>{d}</code>\n"
        f"📦 Order:   <code>{o}</code>\n"
        f"🎫 Ticket:  <code>{t}</code>\n\n"
        "Select to configure:",
        reply_markup=mk)

_GRP_KEYS = {
    "💰 Deposit Group": ("deposit_group_id", "💰 Deposit Group"),
    "📦 Order Group":   ("order_group_id",   "📦 Order Group"),
    "🎫 Ticket Group":  ("ticket_group_id",  "🎫 Ticket Group"),
}

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_grp_type"
                   and m.from_user.id in ADMIN_IDS)
def admin_grp_type_select(msg):
    uid = msg.from_user.id
    if msg.text == "🔙 Admin Menu":
        clear_state(uid); send_msg(msg.chat.id, "Admin:", reply_markup=admin_menu()); return
    if msg.text not in _GRP_KEYS:
        return
    gkey, glabel = _GRP_KEYS[msg.text]
    cur = get_setting(gkey, "0")
    set_state(uid, "adm_grp_id", group_key=gkey, group_label=glabel)
    send_msg(msg.chat.id,
        f"<b>{glabel}</b>\n\n"
        f"Current: <code>{cur}</code>\n\n"
        "Enter Group ID (e.g. <code>-1001234567890</code>):\n"
        "💡 Add @userinfobot to group to get ID.",
        reply_markup=back_cancel())

@bot.message_handler(
    func=lambda m: get_state(m.from_user.id).get("step") == "adm_grp_id"
                   and m.from_user.id in ADMIN_IDS)
def admin_grp_id_input(msg):
    uid = msg.from_user.id
    st  = get_state(uid)
    if msg.text == "🔙 Cancel":
        clear_state(uid); send_msg(msg.chat.id, "❌", reply_markup=admin_menu()); return
    try:
        gid = int(msg.text.strip())
    except ValueError:
        send_msg(msg.chat.id, "❌ Enter a valid group ID:"); return
    set_setting(st["group_key"], str(gid))
    clear_state(uid)
    note = ""
    try:
        bot.send_message(gid,
            f"✅ Connected as <b>{_h(st['group_label'])}</b>!",
            parse_mode="HTML")
        note = " Test message sent!"
    except Exception as e:
        note = f" (test failed: {_h(str(e)[:80])})"
    send_msg(msg.chat.id,
        f"✅ <b>{_h(st['group_label'])}</b> set to <code>{gid}</code>.{note}",
        reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  ADMIN — USER MODE TOGGLE
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(
    func=lambda m: m.text == "👤 User Mode" and m.from_user.id in ADMIN_IDS)
def admin_user_mode(msg):
    uid = msg.from_user.id
    clear_state(uid)
    send_msg(msg.chat.id,
        "👤 User Mode. /admin to return.",
        reply_markup=main_menu(uid))

@bot.message_handler(
    func=lambda m: m.text == "🔙 Admin Menu" and m.from_user.id in ADMIN_IDS)
def admin_back(msg):
    uid = msg.from_user.id
    clear_state(uid)
    send_msg(msg.chat.id, "Admin:", reply_markup=admin_menu())


# ═══════════════════════════════════════════════════════════════════════
#  BACKGROUND STATUS SYNC  (every 60s)
# ═══════════════════════════════════════════════════════════════════════

def _combo_status(statuses):
    """Merge two provider statuses for combo orders: worst wins."""
    rank = {"failed":5,"cancelled":4,"canceled":4,"partial":3,
            "pending":2,"processing":1,"in progress":1,"completed":0,"complete":0}
    ranked = sorted(statuses, key=lambda s: rank.get(s.lower(), 2), reverse=True)
    return ranked[0] if ranked else "pending"


def _sync_loop():
    while True:
        time.sleep(60)
        try:
            for oid, poid, uid, charge, old_st in active_orders_for_sync():
                try:
                    # Combo orders store "like_oid,view_oid"
                    if "," in (poid or ""):
                        oid_like, oid_view = poid.split(",", 1)
                        r1 = smm_check_order(oid_like.strip())
                        r2 = smm_check_order(oid_view.strip())
                        new_st = _combo_status([r1.get("status","pending"), r2.get("status","pending")])
                    else:
                        res    = smm_check_order(poid)
                        new_st = res.get("status", "")
                    if not new_st or new_st.lower() == old_st.lower():
                        continue
                    applied = try_finalize_order(oid, new_st)
                    if not applied:
                        continue
                    nsl = new_st.lower()
                    if nsl in ("canceled", "cancelled", "failed"):
                        add_balance(uid, charge)
                        send_msg(uid,
                            f"📢 Order <b>#{oid}</b> — {new_st}\n"
                            f"💰 Refunded: ${charge:.4f}")
                    elif nsl in ("completed", "complete"):
                        send_msg(uid, f"✅ Order <b>#{oid}</b> Completed!")
                    elif nsl == "partial":
                        send_msg(uid, f"⚠️ Order <b>#{oid}</b> Partial")
                except Exception as e:
                    log.error(f"sync #{oid}: {e}")
        except Exception as e:
            log.error(f"sync loop: {e}")


# ═══════════════════════════════════════════════════════════════════════
#  FALLBACK
# ═══════════════════════════════════════════════════════════════════════

@bot.message_handler(func=lambda m: True)
def fallback(msg):
    uid = msg.from_user.id
    if msg.text in ("🔙 Back to Menu", "🔙 Main Menu", "/menu"):
        clear_state(uid)
        send_msg(msg.chat.id, "🏠", reply_markup=main_menu(uid))
        return
    if uid in ADMIN_IDS and msg.text == "🔙 Admin Menu":
        clear_state(uid)
        send_msg(msg.chat.id, "Admin:", reply_markup=admin_menu())
        return
    send_msg(msg.chat.id,
        "ប្រើប៊ូតុង. /start ម្ដងទៀត.",
        reply_markup=main_menu(uid))


# ═══════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    init_db()
    log.info("SMM Speed Panel Bot starting…")
    threading.Thread(target=_sync_loop, daemon=True).start()
    threading.Thread(target=_start_redirect_server, daemon=True).start()
    bot.remove_webhook()
    while True:
        try:
            bot.infinity_polling(timeout=60, long_polling_timeout=30,
                                 allowed_updates=["message", "callback_query"])
        except Exception as e:
            log.error(f"Polling error: {e}. Restarting in 5s...")
            time.sleep(5)