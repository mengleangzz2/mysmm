"""
redirect.py — Tiny HTTP redirect proxy that hides payment gateway URLs.

When SERVER_URL is set in .env, deeplinks are stored under a random token
and users receive   http://YOUR_IP:8080/r/<token>   instead of the real URL.
Tokens expire after 10 minutes.

If SERVER_URL is not configured, _make_proxy_url() returns the original URL
unchanged (safe fallback — the bot works normally).
"""

import logging
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Dict, Tuple

from config import SERVER_URL, REDIRECT_PORT

log = logging.getLogger(__name__)

# token → (real_url, expiry_timestamp)
_store: Dict[str, Tuple[str, float]] = {}

_TOKEN_TTL  = 600   # seconds (10 min)
_PRUNE_AT   = 500   # prune expired tokens when store exceeds this size


def _make_proxy_url(real_url: str) -> str:
    """Return a proxy URL if SERVER_URL is configured, otherwise return real_url."""
    if not SERVER_URL or not real_url:
        return real_url

    token = secrets.token_urlsafe(10)
    _store[token] = (real_url, time.time() + _TOKEN_TTL)

    # Lazy pruning to keep memory bounded
    if len(_store) > _PRUNE_AT:
        now     = time.time()
        expired = [k for k, v in _store.items() if v[1] < now]
        for k in expired:
            _store.pop(k, None)

    return f"{SERVER_URL}/r/{token}"


class _RedirectHandler(BaseHTTPRequestHandler):
    """Minimal HTTP handler: GET /r/<token> → 302 to real URL."""

    def do_GET(self):
        if self.path.startswith("/r/"):
            token = self.path[3:].split("?")[0].split("#")[0]
            entry = _store.get(token)
            if entry and time.time() < entry[1]:
                self.send_response(302)
                self.send_header("Location", entry[0])
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
        self.send_response(404)
        self.end_headers()

    def log_message(self, *args):
        pass  # suppress per-request access logs


def start_redirect_server() -> None:
    """Start the redirect server in the current thread (intended for a daemon thread)."""
    if not SERVER_URL:
        return
    try:
        server = HTTPServer(("0.0.0.0", REDIRECT_PORT), _RedirectHandler)
        log.info("Redirect proxy on port %d", REDIRECT_PORT)
        server.serve_forever()
    except Exception as e:
        log.error("Redirect server failed: %s", e)
