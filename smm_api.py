"""
smm_api.py — SMM panel (smmspeed.top) API v2 client.

The API URL is locked to https://smmspeed.top/api/v2 and cannot be
pointed at other domains.  The key is read from the DB on every call.
"""

import logging
from typing import Dict

import requests

from config import SMM_API_URL, SMM_API_KEY
from database import get_setting

log = logging.getLogger(__name__)


def _smm_request(**kwargs) -> Dict:
    """POST to the SMM panel API with the current key."""
    url = SMM_API_URL  # locked — never read from DB
    key = get_setting("smm_api_key", SMM_API_KEY)
    kwargs["key"] = key
    try:
        r = requests.post(url, data=kwargs, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        log.error("smm_request: %s", e)
        return {"error": str(e)}


def smm_create_order(
    service_id: str,
    link: str,
    quantity: int,
    username: str = "",
    comment: str  = "",
    reaction: str = "",
) -> Dict:
    """Place a new order on the SMM panel."""
    params: Dict = {
        "action":   "add",
        "service":  service_id,
        "link":     link,
        "quantity": quantity,
    }
    if username: params["username"]  = username
    if comment:  params["comments"]  = comment
    if reaction: params["reaction"]  = reaction
    return _smm_request(**params)


def smm_check_order(provider_oid: str) -> Dict:
    """Fetch current status of an order from the SMM panel."""
    return _smm_request(action="status", order=provider_oid)


def smm_cancel_order(provider_oid: str) -> Dict:
    """Request cancellation of an order on the SMM panel."""
    return _smm_request(action="cancel", orders=provider_oid)


def parse_order_id(result: Dict) -> str:
    """Extract provider order ID from a create-order response.

    Handles multiple key names used by different SMM panels.
    """
    return str(
        result.get("order")    or result.get("order_id") or
        result.get("id")       or result.get("orderId")  or ""
    )