"""
database.py — All SQLite operations.

Single responsibility: read/write the database.
No bot logic, no Telegram API calls here.
"""

import logging
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from config import (
    DB_PATH, SMM_API_KEY, SMM_API_URL,
    PAYMENT_API_KEY, PAYMENT_BASE_URL,
    DEPOSIT_GROUP_ID, ORDER_GROUP_ID, TICKET_GROUP_ID,
)
from platforms import PLATFORMS

log = logging.getLogger(__name__)


# ── Connection helper ────────────────────────────────────────────────────

def _db() -> sqlite3.Connection:
    """Open a SQLite connection. Use as context manager for auto-commit."""
    return sqlite3.connect(DB_PATH)


# ── In-memory caches (populated at startup, kept in sync on writes) ──────

_pkg_cache: Dict[str, List[Tuple]] = {}   # "platform:skey" → [(qty, price, desc), …]
_pid_cache:  Dict[str, str]         = {}   # "platform:skey" → provider_id
_pid2_cache: Dict[str, str]         = {}   # "platform:skey" → provider_id2 (combo like)


# ═══════════════════════════════════════════════════════════════════════
#  SCHEMA & MIGRATIONS
# ═══════════════════════════════════════════════════════════════════════

def init_db() -> None:
    """Create tables if absent, run migrations, seed defaults."""
    conn = _db()
    c    = conn.cursor()

    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id    INTEGER PRIMARY KEY,
            username   TEXT    DEFAULT '',
            full_name  TEXT    DEFAULT '',
            balance    REAL    DEFAULT 0,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS orders (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER,
            provider_oid TEXT    DEFAULT '',
            service_name TEXT,
            platform     TEXT,
            link         TEXT    DEFAULT '',
            username     TEXT    DEFAULT '',
            comment      TEXT    DEFAULT '',
            reaction     TEXT    DEFAULT '',
            quantity     INTEGER,
            charge_user  REAL,
            charge_cost  REAL    DEFAULT 0,
            status       TEXT    DEFAULT 'Pending',
            created_at   TEXT
        );
        CREATE TABLE IF NOT EXISTS deposits (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id        INTEGER,
            amount         REAL,
            transaction_id TEXT,
            status         TEXT    DEFAULT 'pending',
            created_at     TEXT
        );
        CREATE TABLE IF NOT EXISTS tickets (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER,
            order_id   INTEGER DEFAULT 0,
            type       TEXT,
            message    TEXT,
            screenshot TEXT    DEFAULT '',
            status     TEXT    DEFAULT 'open',
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE TABLE IF NOT EXISTS service_config (
            platform       TEXT,
            service_key    TEXT,
            provider_id    TEXT    DEFAULT '',
            name           TEXT,
            need_link      INTEGER DEFAULT 1,
            need_username  INTEGER DEFAULT 0,
            need_comment   INTEGER DEFAULT 0,
            multi_comment  INTEGER DEFAULT 0,
            reaction_types TEXT    DEFAULT '',
            provider_id2   TEXT    DEFAULT '',
            PRIMARY KEY (platform, service_key)
        );
        CREATE TABLE IF NOT EXISTS service_packages (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            platform    TEXT,
            service_key TEXT,
            quantity    INTEGER,
            price       REAL,
            description TEXT    DEFAULT '',
            sort_order  INTEGER DEFAULT 0
        );
    """)

    # Safe column additions (ignored if already exist)
    for table, col, defn in [
        ("service_config",    "need_username",  "INTEGER DEFAULT 0"),
        ("service_config",    "need_comment",   "INTEGER DEFAULT 0"),
        ("service_config",    "multi_comment",  "INTEGER DEFAULT 0"),
        ("service_config",    "reaction_types", "TEXT DEFAULT ''"),
        ("orders",            "reaction",       "TEXT DEFAULT ''"),
        ("orders",            "charge_cost",    "REAL DEFAULT 0"),
        ("orders",            "username",       "TEXT DEFAULT ''"),
        ("orders",            "comment",        "TEXT DEFAULT ''"),
        ("service_packages",  "description",    "TEXT DEFAULT ''"),
        ("service_packages",  "sort_order",     "INTEGER DEFAULT 0"),
        ("tickets",           "screenshot",     "TEXT DEFAULT ''"),
        ("service_config",    "provider_id2",   "TEXT DEFAULT ''"),
    ]:
        _add_column_if_missing(c, table, col, defn)

    _migrate_fb_reactions_split(c)

    # Seed default settings (INSERT OR IGNORE = safe to call every start)
    defaults = {
        "smm_api_key":      SMM_API_KEY,
        "smm_api_url":      SMM_API_URL,
        "payment_api_key":  PAYMENT_API_KEY,
        "payment_base_url": PAYMENT_BASE_URL,
        "how_to_buy_video": "",
        "deposit_group_id": DEPOSIT_GROUP_ID or "0",
        "order_group_id":   ORDER_GROUP_ID   or "0",
        "ticket_group_id":  TICKET_GROUP_ID  or "0",
        "welcome_message":  "",
    }
    for k, v in defaults.items():
        c.execute("INSERT OR IGNORE INTO settings (key,value) VALUES (?,?)", (k, v))

    conn.commit()
    conn.close()

    # Warm the in-memory caches
    _load_pkg_cache()
    _load_pid_cache()


def _add_column_if_missing(cursor, table: str, column: str, col_def: str) -> None:
    try:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")
        log.info("Migration: added %s.%s", table, column)
    except Exception:
        pass  # Column already exists — normal on fresh / already-migrated DB


def _migrate_fb_reactions_split(cursor) -> None:
    """One-time: split old single 'fb_reactions' row into 7 per-reaction rows."""
    try:
        old = cursor.execute(
            "SELECT provider_id FROM service_config "
            "WHERE platform='facebook' AND service_key='fb_reactions'"
        ).fetchone()
        if not old:
            return
        old_pid = old[0] or ""
        reaction_keys = {
            "fb_reactions_like":  "👍 FB Like Reactions",
            "fb_reactions_love":  "🥰 FB Love Reactions",
            "fb_reactions_haha":  "😂 FB Haha Reactions",
            "fb_reactions_care":  "🤗 FB Care Reactions",
            "fb_reactions_sad":   "😢 FB Sad Reactions",
            "fb_reactions_wow":   "😮 FB Wow Reactions",
            "fb_reactions_angry": "😡 FB Angry Reactions",
        }
        for rkey, rname in reaction_keys.items():
            exists = cursor.execute(
                "SELECT 1 FROM service_config WHERE platform='facebook' AND service_key=?",
                (rkey,)).fetchone()
            if not exists:
                cursor.execute(
                    "INSERT INTO service_config "
                    "(platform,service_key,provider_id,name,need_link,"
                    " need_username,need_comment,multi_comment,reaction_types)"
                    " VALUES (?,?,?,?,1,0,0,0,'')",
                    ("facebook", rkey, old_pid, rname))
        cursor.execute(
            "DELETE FROM service_config WHERE platform='facebook' AND service_key='fb_reactions'")
        cursor.execute(
            "DELETE FROM service_packages WHERE platform='facebook' AND service_key='fb_reactions'")
        log.info("Migration: split fb_reactions → 7 reaction rows")
    except Exception as e:
        log.error("_migrate_fb_reactions_split: %s", e)


# ── Cache loaders ────────────────────────────────────────────────────────

def _load_pkg_cache() -> None:
    global _pkg_cache
    _pkg_cache = {}
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT platform,service_key,quantity,price,description "
                "FROM service_packages ORDER BY sort_order,quantity"
            ).fetchall()
        for p, s, qty, price, desc in rows:
            _pkg_cache.setdefault(f"{p}:{s}", []).append((qty, price, desc or ""))
    except Exception as e:
        log.error("_load_pkg_cache: %s", e)


def _load_pid_cache() -> None:
    global _pid_cache, _pid2_cache
    _pid_cache = {}
    _pid2_cache = {}
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT platform,service_key,provider_id,provider_id2 FROM service_config"
            ).fetchall()
        for p, s, pid, pid2 in rows:
            _pid_cache[f"{p}:{s}"]  = pid  or ""
            _pid2_cache[f"{p}:{s}"] = pid2 or ""
    except Exception as e:
        log.error("_load_pid_cache: %s", e)


# ═══════════════════════════════════════════════════════════════════════
#  SETTINGS
# ═══════════════════════════════════════════════════════════════════════

def get_setting(key: str, default: str = "") -> str:
    try:
        with _db() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key=?", (key,)
            ).fetchone()
        return row[0] if row else default
    except Exception:
        return default


def set_setting(key: str, value: str) -> None:
    with _db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key,value) VALUES (?,?)", (key, value)
        )


# ═══════════════════════════════════════════════════════════════════════
#  USERS
# ═══════════════════════════════════════════════════════════════════════

def ensure_user(uid: int, username: str = "", full_name: str = "") -> None:
    """Insert user if not exists, then update username/name."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _db() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id,username,full_name,balance,created_at) "
            "VALUES (?,?,?,0,?)",
            (uid, username or "", full_name or "", now))
        conn.execute(
            "UPDATE users SET username=?,full_name=? WHERE user_id=?",
            (username or "", full_name or "", uid))


def get_user(uid: int) -> Optional[tuple]:
    with _db() as conn:
        return conn.execute(
            "SELECT user_id,username,full_name,balance,created_at "
            "FROM users WHERE user_id=?", (uid,)
        ).fetchone()


def get_balance(uid: int) -> float:
    with _db() as conn:
        row = conn.execute(
            "SELECT balance FROM users WHERE user_id=?", (uid,)
        ).fetchone()
    return round(float(row[0]), 4) if row else 0.0


def add_balance(uid: int, amount: float) -> None:
    with _db() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id,balance,created_at) VALUES (?,0,?)",
            (uid, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.execute(
            "UPDATE users SET balance=balance+? WHERE user_id=?", (amount, uid))


def remove_balance(uid: int, amount: float) -> None:
    with _db() as conn:
        conn.execute(
            "UPDATE users SET balance=balance-? WHERE user_id=?", (amount, uid))


def all_user_ids() -> List[int]:
    with _db() as conn:
        return [r[0] for r in conn.execute("SELECT user_id FROM users").fetchall()]


def count_user_orders(uid: int) -> int:
    with _db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE user_id=?", (uid,)
        ).fetchone()
    return row[0] if row else 0


# ═══════════════════════════════════════════════════════════════════════
#  ORDERS
#
#  Column index reference:
#  0=id  1=user_id  2=provider_oid  3=service_name  4=platform
#  5=link  6=username  7=comment  8=reaction  9=quantity
#  10=charge_user  11=charge_cost  12=status  13=created_at
# ═══════════════════════════════════════════════════════════════════════

def save_order(
    user_id: int, provider_oid: str, service_name: str, platform: str,
    link: str, username: str, comment: str, reaction: str,
    quantity: int, charge_user: float, charge_cost: float,
    status: str = "Pending",
) -> int:
    with _db() as conn:
        cur = conn.execute(
            "INSERT INTO orders "
            "(user_id,provider_oid,service_name,platform,link,username,comment,"
            " reaction,quantity,charge_user,charge_cost,status,created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (user_id, provider_oid, service_name, platform, link, username,
             comment, reaction, quantity, charge_user, charge_cost, status,
             datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    return cur.lastrowid


def get_order(oid: int) -> Optional[tuple]:
    with _db() as conn:
        return conn.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()


def user_orders(uid: int, limit: int = 25) -> List[tuple]:
    with _db() as conn:
        return conn.execute(
            "SELECT id,service_name,link,quantity,charge_user,status,created_at "
            "FROM orders WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (uid, limit)).fetchall()


def all_orders(limit: int = 50) -> List[tuple]:
    with _db() as conn:
        return conn.execute(
            "SELECT id,user_id,provider_oid,service_name,quantity,"
            "charge_user,status,created_at "
            "FROM orders ORDER BY id DESC LIMIT ?", (limit,)).fetchall()


def orders_by_status(statuses: List[str], limit: int = 50) -> List[tuple]:
    ph = ",".join("?" * len(statuses))
    sl = [s.lower() for s in statuses]
    with _db() as conn:
        return conn.execute(
            f"SELECT id,user_id,provider_oid,service_name,quantity,"
            f"charge_user,status,created_at "
            f"FROM orders WHERE LOWER(status) IN ({ph}) ORDER BY id DESC LIMIT ?",
            (*sl, limit)).fetchall()


def active_orders_for_sync() -> List[tuple]:
    """Return orders that still need status polling (non-terminal, have provider OID)."""
    with _db() as conn:
        return conn.execute(
            "SELECT id,provider_oid,user_id,charge_user,status FROM orders "
            "WHERE provider_oid!='' "
            "AND LOWER(status) NOT IN "
            "('completed','complete','partial','canceled','cancelled','failed')"
        ).fetchall()


def non_working_orders() -> List[tuple]:
    """Pending / Processing orders — for admin copy-paste to provider panel."""
    with _db() as conn:
        return conn.execute(
            "SELECT id,user_id,provider_oid,service_name,quantity,"
            "charge_user,status,created_at "
            "FROM orders WHERE LOWER(status) IN ('pending','in progress','processing') "
            "ORDER BY id DESC"
        ).fetchall()


def update_order_status(oid: int, status: str) -> None:
    with _db() as conn:
        conn.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))


def try_finalize_order(oid: int, new_st: str) -> bool:
    """Atomically update status only if not already terminal.

    Returns True if the row was actually changed — prevents double-refund
    when _sync_loop and user refresh_status run concurrently.
    """
    terminal = ("completed", "complete", "partial",
                 "canceled", "cancelled", "failed")
    with _db() as conn:
        cur = conn.execute(
            "UPDATE orders SET status=? WHERE id=? "
            f"AND LOWER(status) NOT IN ({','.join('?'*len(terminal))})",
            (new_st, oid, *terminal))
    return cur.rowcount > 0


def order_stats() -> Dict[str, int]:
    with _db() as conn:
        def cnt(q, *a): return conn.execute(q, *a).fetchone()[0]
        return {
            "total":    cnt("SELECT COUNT(*) FROM orders"),
            "pending":  cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status)='pending'"),
            "progress": cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status) IN ('in progress','processing')"),
            "done":     cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status) IN ('completed','complete')"),
            "partial":  cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status)='partial'"),
            "canceled": cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status) IN ('canceled','cancelled')"),
            "failed":   cnt("SELECT COUNT(*) FROM orders WHERE LOWER(status)='failed'"),
        }


# ═══════════════════════════════════════════════════════════════════════
#  DEPOSITS
# ═══════════════════════════════════════════════════════════════════════

def save_deposit(uid: int, amount: float, txid: str) -> None:
    with _db() as conn:
        conn.execute(
            "INSERT INTO deposits (user_id,amount,transaction_id,status,created_at) "
            "VALUES (?,?,?,?,?)",
            (uid, amount, txid, "pending",
             datetime.now().strftime("%Y-%m-%d %H:%M:%S")))


def update_deposit_status(txid: str, status: str) -> None:
    with _db() as conn:
        conn.execute(
            "UPDATE deposits SET status=? WHERE transaction_id=?", (status, txid))


# ═══════════════════════════════════════════════════════════════════════
#  TICKETS
# ═══════════════════════════════════════════════════════════════════════

def save_ticket(uid: int, order_id: int, ttype: str,
                message: str, screenshot: str = "") -> None:
    with _db() as conn:
        conn.execute(
            "INSERT INTO tickets "
            "(user_id,order_id,type,message,screenshot,status,created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (uid, order_id, ttype, message, screenshot or "", "open",
             datetime.now().strftime("%Y-%m-%d %H:%M:%S")))


def ticket_count_24h(uid: int) -> int:
    since = (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    with _db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE user_id=? AND created_at>=?",
            (uid, since)).fetchone()
    return row[0] if row else 0


# ═══════════════════════════════════════════════════════════════════════
#  SERVICE CONFIG & PACKAGES
# ═══════════════════════════════════════════════════════════════════════

def get_all_platforms() -> List[str]:
    """Return all platform keys (built-in + any admin-added ones)."""
    platforms = list(PLATFORMS.keys())
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT DISTINCT platform FROM service_config"
            ).fetchall()
        for (p,) in rows:
            if p and p not in platforms:
                platforms.append(p)
    except Exception:
        pass
    return platforms


def get_services_for_platform(platform: str) -> List[Tuple[str, str]]:
    """Return [(service_key, display_name), …] for a platform."""
    result: List[Tuple[str, str]] = []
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
    """Return service flags from DB, falling back to PLATFORMS dict."""
    try:
        with _db() as conn:
            row = conn.execute(
                "SELECT need_link,need_username,need_comment,multi_comment,reaction_types "
                "FROM service_config WHERE platform=? AND service_key=?",
                (platform, skey)).fetchone()
        if row:
            return {
                "need_link":      bool(row[0]),
                "need_username":  bool(row[1]),
                "need_comment":   bool(row[2]),
                "multi_comment":  bool(row[3]),
                "reaction_types": [x.strip() for x in (row[4] or "").split(",") if x.strip()],
            }
    except Exception:
        pass
    svc = PLATFORMS.get(platform, {}).get("services", {}).get(skey, {})
    return {
        "need_link":      svc.get("need_link", True),
        "need_username":  svc.get("need_username", False),
        "need_comment":   svc.get("need_comment", False),
        "multi_comment":  svc.get("multi_comment", False),
        "reaction_types": svc.get("reaction_types", []),
    }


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
    return (PLATFORMS.get(platform, {})
            .get("services", {}).get(skey, {}).get("name", skey))


def get_packages(platform: str, skey: str) -> List[Tuple]:
    key = f"{platform}:{skey}"
    if key in _pkg_cache:
        return _pkg_cache[key]
    pkgs = (PLATFORMS.get(platform, {})
            .get("services", {}).get(skey, {}).get("packages", []))
    return [(p[0], p[1], p[2] if len(p) > 2 else "") for p in pkgs]


def get_provider_id(platform: str, skey: str) -> str:
    return _pid_cache.get(f"{platform}:{skey}", "")


def get_provider_id2(platform: str, skey: str) -> str:
    """Return secondary provider_id (combo services only, e.g. likes ID for likes+views)."""
    return _pid2_cache.get(f"{platform}:{skey}", "")


def save_service_config(
    platform: str, skey: str, provider_id: str, name: str,
    need_link: int = 1, need_username: int = 0,
    need_comment: int = 0, multi_comment: int = 0,
    reaction_types: str = "",
) -> None:
    with _db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO service_config "
            "(platform,service_key,provider_id,name,need_link,need_username,"
            " need_comment,multi_comment,reaction_types) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (platform, skey, provider_id, name,
             need_link, need_username, need_comment, multi_comment, reaction_types))
    _pid_cache[f"{platform}:{skey}"] = provider_id


def update_provider_id(platform: str, skey: str, provider_id: str) -> None:
    """Update provider_id only, preserving all other service flags."""
    with _db() as conn:
        existing = conn.execute(
            "SELECT name FROM service_config WHERE platform=? AND service_key=?",
            (platform, skey)).fetchone()
        if existing:
            conn.execute(
                "UPDATE service_config SET provider_id=? "
                "WHERE platform=? AND service_key=?",
                (provider_id, platform, skey))
        else:
            svc = PLATFORMS.get(platform, {}).get("services", {}).get(skey, {})
            conn.execute(
                "INSERT INTO service_config "
                "(platform,service_key,provider_id,name,need_link,need_username,"
                " need_comment,multi_comment,reaction_types) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (platform, skey, provider_id,
                 svc.get("name", skey),
                 1 if svc.get("need_link", True)    else 0,
                 1 if svc.get("need_username", False) else 0,
                 1 if svc.get("need_comment", False)  else 0,
                 1 if svc.get("multi_comment", False) else 0,
                 ",".join(svc.get("reaction_types", []))))
    _pid_cache[f"{platform}:{skey}"] = provider_id


def update_provider_id_combo(platform: str, skey: str,
                              pid_like: str, pid_view: str) -> None:
    """Set both provider IDs for a combo service (e.g. tiktok_likes_views).

    provider_id  = likes service ID (placed first)
    provider_id2 = views service ID (placed second)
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


def save_packages(platform: str, skey: str, packages: List[Tuple]) -> None:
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
    _pkg_cache[f"{platform}:{skey}"] = list(packages)


def delete_package(platform: str, skey: str, qty: int) -> None:
    pkgs = [p for p in get_packages(platform, skey) if p[0] != qty]
    save_packages(platform, skey, pkgs)