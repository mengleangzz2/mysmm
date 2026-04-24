"""
utils.py — Shared helpers: HTML escaping, formatters, send wrappers.

All functions here are pure utilities with no business logic.
"""

import html
import logging
import re
from typing import Optional

from telebot import TeleBot

log = logging.getLogger(__name__)

# Injected at startup by main.py
bot: Optional[TeleBot] = None


# ── HTML helpers ─────────────────────────────────────────────────────────

def _h(text) -> str:
    """HTML-escape any value for safe use in parse_mode=HTML messages."""
    return html.escape(str(text))


# ── Text formatters ──────────────────────────────────────────────────────

def _sep() -> str:
    return "─" * 30


def _box(title: str) -> str:
    return f"{'═'*28}\n  {title}\n{'═'*28}"


def _fmt_qty(qty: int) -> str:
    """Format large quantities: 1000 → '1K', 1500000 → '1.5M'."""
    if qty >= 1_000_000:
        return f"{qty//1_000_000}M" if qty % 1_000_000 == 0 else f"{qty/1_000_000:.1f}M"
    if qty >= 1_000:
        return f"{qty//1_000}K" if qty % 1_000 == 0 else f"{qty/1_000:.1f}K"
    return str(qty)


def _pkg_tier(idx: int, total: int) -> str:
    """Return tier emoji based on position in package list."""
    if total <= 1:
        return "💯"
    ratio = idx / (total - 1)
    if ratio < 0.30:   return "💯"
    elif ratio < 0.60: return "🔥"
    elif ratio < 0.90: return "🚀"
    else:              return "🏆"


def _pkg_btn_label(idx: int, total: int, qty: int, price: float, desc: str) -> str:
    tier  = _pkg_tier(idx, total)
    label = desc if desc else _fmt_qty(qty)
    return f"{tier} {label} — ${price:.2f}"


# ── Status emojis ────────────────────────────────────────────────────────

STATUS_EMOJI = {
    "pending":    "⏳", "processing": "🔄", "in progress": "🔄",
    "completed":  "✅", "complete":   "✅", "partial":     "⚠️",
    "canceled":   "❌", "cancelled":  "❌", "failed":      "💥",
}


def _sem(status: str) -> str:
    """Return the emoji for an order status."""
    return STATUS_EMOJI.get(status.lower(), "📋")


# ── Button text strippers ────────────────────────────────────────────────

def _strip_btn(text: str) -> str:
    """Strip leading emoji + optional variation selector + space.

    '📱 🎵 TikTok' → '🎵 TikTok'
    """
    i = 0
    if i < len(text) and ord(text[i]) > 0x2000:
        i += 1
    if i < len(text) and text[i] == "\ufe0f":
        i += 1
    if i < len(text) and text[i] == " ":
        i += 1
    return text[i:]


def _strip_svc_btn(text: str) -> str:
    """Strip '📦 ' prefix AND trailing ' [provider_id]' suffix.

    '📦 👤 FB Followers [1424]' → '👤 FB Followers'
    """
    raw     = _strip_btn(text)
    bracket = raw.rfind(" [")
    if bracket != -1:
        raw = raw[:bracket]
    return raw.strip()


def _strip_count(text: str) -> str:
    """Strip trailing '(N)' count added to order filter buttons.

    '⏳ Pending (5)' → '⏳ Pending'
    """
    return re.sub(r"\s*\(\d+\)$", "", text.strip())


# ── Send helpers ─────────────────────────────────────────────────────────

def send_msg(chat_id, text: str, **kwargs):
    """Send a HTML-parsed message, swallowing errors."""
    try:
        return bot.send_message(chat_id, text, parse_mode="HTML", **kwargs)
    except Exception as e:
        log.error("send_msg %s: %s", chat_id, e)


def send_group(setting_key: str, text: str, photo_id: str = "") -> None:
    """Send a notification to a configured group (deposit / order / ticket)."""
    from database import get_setting  # local import avoids circular deps
    try:
        gid = int(get_setting(setting_key, "0"))
        if not gid:
            return
        if photo_id:
            bot.send_photo(gid, photo_id, caption=text, parse_mode="HTML")
        else:
            bot.send_message(gid, text, parse_mode="HTML")
    except Exception as e:
        log.error("send_group %s: %s", setting_key, e)


def _try_delete(m) -> None:
    """Delete a message, ignoring errors (e.g. already deleted)."""
    try:
        bot.delete_message(m.chat.id, m.message_id)
    except Exception:
        pass


def _try_edit(m, text: str) -> None:
    """Edit message text in-place; fall back to new message on failure."""
    try:
        bot.edit_message_text(
            text, chat_id=m.chat.id,
            message_id=m.message_id, parse_mode="HTML")
    except Exception:
        send_msg(m.chat.id, text)
