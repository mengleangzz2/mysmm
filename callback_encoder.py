"""
callback_encoder.py — Compact callback_data encoder.

Telegram limits callback_data to 64 bytes.  Long values (platform keys,
service keys, prices, reactions) are stored in a process-level dict keyed
by a 12-char MD5 prefix.  The bot sends the short key; on receipt it looks
up the original value.

⚠️  The map lives in memory only — inline keyboards from before a bot
    restart will silently fail (handlers check for None and return early).
"""

import hashlib
from typing import Dict, Optional

_cb_map: Dict[str, str] = {}


def enc(prefix: str, value: str) -> str:
    """Encode *value* and return a short callback_data string."""
    h   = hashlib.md5(value.encode("utf-8")).hexdigest()[:12]
    key = f"{prefix}:{h}"
    _cb_map[key] = value
    return key


def dec(data: str, prefix: str) -> Optional[str]:
    """Decode callback_data back to the original value, or None if not found."""
    if not data.startswith(f"{prefix}:"):
        return None
    return _cb_map.get(data)
