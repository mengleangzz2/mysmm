"""
keyboards.py — All ReplyKeyboard and InlineKeyboard builders.

Functions return keyboard markup objects; they never send messages.
"""

from typing import Set
from telebot.types import ReplyKeyboardMarkup, KeyboardButton

from platforms import PLATFORMS
from database import get_all_platforms


# ── User keyboards ────────────────────────────────────────────────────────

def main_menu(uid: int) -> ReplyKeyboardMarkup:
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    mk.add(
        KeyboardButton("👤 Account"),
        KeyboardButton("💰 Add Funds"),
        KeyboardButton("🛒 Services"),
        KeyboardButton("🎫 Tickets"),
        KeyboardButton("📜 Order History"),
        KeyboardButton("📖 How to Buy"),
    )
    return mk


# ── Admin keyboards ───────────────────────────────────────────────────────

def admin_menu() -> ReplyKeyboardMarkup:
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    mk.add(
        KeyboardButton("📂 View Services"),
        KeyboardButton("➕ Add Platform"),
        KeyboardButton("📦 Add Service"),
        KeyboardButton("✏️ Edit Packages"),
        KeyboardButton("🔗 Set Provider ID"),
        KeyboardButton("📊 Orders Mgmt"),
        KeyboardButton("💵 Payment Mgmt"),
        KeyboardButton("📢 Broadcast"),
        KeyboardButton("🎬 Setup Video"),
        KeyboardButton("💬 Welcome Msg"),
        KeyboardButton("⚙️ Settings"),
        KeyboardButton("👤 User Mode"),
    )
    return mk


def back_cancel() -> ReplyKeyboardMarkup:
    mk = ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
    mk.add(KeyboardButton("🔙 Cancel"))
    return mk


def admin_platform_kb() -> ReplyKeyboardMarkup:
    """Platform picker used in admin service/package/provider-ID flows."""
    mk = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    for plat in get_all_platforms():
        name = PLATFORMS.get(plat, {}).get("name", plat.capitalize())
        mk.add(KeyboardButton(name))
    mk.add(KeyboardButton("🔙 Cancel"))
    return mk


def valid_platform_names() -> Set[str]:
    """Set of all valid platform display names — used to validate admin input."""
    return {
        PLATFORMS.get(p, {}).get("name", p.capitalize())
        for p in get_all_platforms()
    }
