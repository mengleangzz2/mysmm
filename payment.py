"""
payment.py — ABA PayWay KHQR payment gateway client.

Endpoint base : https://payway.sktopupstore.com
Prefix        : /api/aba/payment-gateway/payment

Endpoints used:
  POST /create-payment            — generate KHQR + deeplink
  POST /check-payment/transaction_id  — check by TxID
  POST /check-payment/md5         — fallback MD5 check
"""

import hashlib
import logging
from typing import Dict

import requests

from config import PAYMENT_API_KEY, PAYMENT_BASE_URL
from database import get_setting

log = logging.getLogger(__name__)

_PREFIX = "/api/aba/payment-gateway/payment"


class PaymentClient:
    """Thin wrapper around the ABA PayWay KHQR gateway.

    API key and base URL are read from the DB on every call so that
    admin changes via ⚙️ Settings take effect immediately.
    """

    # ── Internal helpers ────────────────────────────────────────────────

    @property
    def _api_key(self) -> str:
        return get_setting("payment_api_key", PAYMENT_API_KEY)

    @property
    def _base_url(self) -> str:
        return get_setting("payment_base_url", PAYMENT_BASE_URL).rstrip("/")

    def _headers(self) -> Dict[str, str]:
        key = self._api_key
        return {
            "X-API-Key":     key,
            "Authorization": f"Bearer {key}",
            "Content-Type":  "application/json",
            "Accept":        "application/json",
        }

    def _url(self, path: str) -> str:
        return f"{self._base_url}{_PREFIX}/{path.lstrip('/')}"

    # ── Public API ──────────────────────────────────────────────────────

    def create_payment(self, amount: float, note: str = "SMM Deposit") -> Dict:
        """POST /create-payment — returns raw gateway response dict."""
        url = self._url("create-payment")
        try:
            r = requests.post(
                url,
                json={"amount": f"{amount:.2f}", "currency": "USD", "note": note},
                headers=self._headers(),
                timeout=15,
            )
            log.info("create_payment HTTP %s: %s", r.status_code, r.text[:300])
            if r.status_code == 403:
                return {"error": "Payment gateway rejected (IP not whitelisted)."}
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.error("create_payment error: %s", e)
            return {"error": str(e)}

    def check_payment(self, txid: str) -> Dict:
        """Check payment status by transaction ID; falls back to MD5."""
        url = self._url("check-payment/transaction_id")
        try:
            r = requests.post(
                url,
                json={"transaction_id": txid},
                headers=self._headers(),
                timeout=15,
            )
            log.info("check_payment(txid) HTTP %s: %s", r.status_code, r.text[:300])
            if r.status_code == 403:
                return {"error": "IP not whitelisted"}
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.warning("check_payment txid failed (%s), trying md5", e)
            return self._check_by_md5(txid)

    def _check_by_md5(self, txid: str) -> Dict:
        url = self._url("check-payment/md5")
        try:
            r = requests.post(
                url,
                json={"md5": hashlib.md5(txid.encode()).hexdigest(),
                      "transaction_id": txid},
                headers=self._headers(),
                timeout=15,
            )
            log.info("check_payment(md5) HTTP %s: %s", r.status_code, r.text[:300])
            if r.status_code == 403:
                return {"error": "IP not whitelisted"}
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.error("check_payment md5 error: %s", e)
            return {"error": str(e)}

    # ── Response parsers ────────────────────────────────────────────────

    @staticmethod
    def parse_create(resp: Dict) -> Dict:
        """Extract txid / qr_string / qr_image / deeplink from any envelope shape."""
        d = resp
        for wrapper in ("data", "result", "payment"):
            if isinstance(resp.get(wrapper), dict):
                d = resp[wrapper]
                break

        return {
            "txid": str(
                d.get("transaction_id") or d.get("tran_id") or d.get("txid") or
                d.get("id") or d.get("ref") or
                resp.get("transaction_id") or resp.get("tran_id") or ""
            ),
            "qr_string": str(
                d.get("qr_string") or d.get("qr_code") or d.get("khqr") or
                d.get("qr") or
                resp.get("qr_string") or resp.get("qr_code") or resp.get("khqr") or ""
            ),
            "qr_image": str(
                d.get("qr_image") or d.get("qr_url") or d.get("image_url") or
                d.get("image") or
                resp.get("qr_image") or resp.get("qr_url") or ""
            ),
            "deeplink": str(
                d.get("deeplink") or d.get("deep_link") or d.get("abapay_deeplink") or
                d.get("app_link") or
                resp.get("deeplink") or resp.get("deep_link") or ""
            ),
        }

    @staticmethod
    def parse_check(resp: Dict) -> str:
        """Normalise check-payment response → 'paid' | 'pending' | 'expired' | 'failed'."""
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


# Module-level singleton — import this everywhere
payment_client = PaymentClient()
