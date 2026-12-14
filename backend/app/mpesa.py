"""M-Pesa Daraja: Lipa na M-Pesa Online (STK push) and status query.

MPESA_ENV=simulate never calls Safaricom: payments succeed a few seconds after the request,
so the whole flow can be tested before the till is approved. It is refused in production."""
import base64
import time
import uuid
from datetime import datetime

import httpx

from .config import get_settings
from .geo import TZ

BASE = {"sandbox": "https://sandbox.safaricom.co.ke", "production": "https://api.safaricom.co.ke"}
_token: dict = {"value": "", "exp": 0.0}


class MpesaError(Exception):
    pass


def _base() -> str:
    return BASE[get_settings().mpesa_env]


def _access_token() -> str:
    s = get_settings()
    if _token["value"] and _token["exp"] > time.time() + 60:
        return _token["value"]
    if not (s.mpesa_consumer_key and s.mpesa_consumer_secret):
        raise MpesaError("M-Pesa is not configured yet")
    r = httpx.get(f"{_base()}/oauth/v1/generate", params={"grant_type": "client_credentials"},
                  auth=(s.mpesa_consumer_key, s.mpesa_consumer_secret), timeout=20)
    if r.status_code != 200:
        raise MpesaError("Could not connect to M-Pesa. Try again shortly")
    data = r.json()
    _token.update(value=data["access_token"], exp=time.time() + int(data.get("expires_in", 3599)))
    return _token["value"]


def _password(ts: str) -> str:
    s = get_settings()
    return base64.b64encode(f"{s.mpesa_shortcode}{s.mpesa_passkey}{ts}".encode()).decode()


def stk_push(phone: str, amount: int, reference: str, description: str) -> dict:
    """Returns {"checkout_request_id", "merchant_request_id"}."""
    s = get_settings()
    if s.mpesa_env == "simulate":
        return {"checkout_request_id": f"SIM-{uuid.uuid4().hex[:20]}", "merchant_request_id": "SIM"}
    ts = datetime.now(TZ).strftime("%Y%m%d%H%M%S")
    till = s.mpesa_type == "till"
    body = {
        "BusinessShortCode": s.mpesa_shortcode,
        "Password": _password(ts),
        "Timestamp": ts,
        "TransactionType": "CustomerBuyGoodsOnline" if till else "CustomerPayBillOnline",
        "Amount": int(amount),
        "PartyA": phone,
        "PartyB": s.mpesa_till if till else s.mpesa_shortcode,
        "PhoneNumber": phone,
        "CallBackURL": f"{s.public_api_url}/api/payments/mpesa/callback/{s.mpesa_callback_token}",
        "AccountReference": reference[:12],
        "TransactionDesc": description[:13],
    }
    r = httpx.post(f"{_base()}/mpesa/stkpush/v1/processrequest", json=body,
                   headers={"Authorization": f"Bearer {_access_token()}"}, timeout=30)
    data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200 or data.get("ResponseCode") != "0":
        raise MpesaError(data.get("errorMessage") or data.get("ResponseDescription")
                         or "M-Pesa did not accept the request. Check the phone number and try again")
    return {"checkout_request_id": data["CheckoutRequestID"], "merchant_request_id": data.get("MerchantRequestID", "")}


def stk_query(checkout_request_id: str) -> dict | None:
    """Ask Safaricom for the result of an STK push. Returns {"status", "desc"} or None if still pending."""
    s = get_settings()
    if s.mpesa_env == "simulate":
        return None
    ts = datetime.now(TZ).strftime("%Y%m%d%H%M%S")
    body = {"BusinessShortCode": s.mpesa_shortcode, "Password": _password(ts), "Timestamp": ts,
            "CheckoutRequestID": checkout_request_id}
    try:
        r = httpx.post(f"{_base()}/mpesa/stkpushquery/v1/query", json=body,
                       headers={"Authorization": f"Bearer {_access_token()}"}, timeout=20)
        data = r.json()
    except (httpx.HTTPError, ValueError, MpesaError):
        return None
    code = str(data.get("ResultCode", ""))
    if code == "":
        return None  # still being processed
    return {"status": "success" if code == "0" else "failed", "desc": data.get("ResultDesc", "")}


def parse_callback(body: dict) -> dict:
    cb = body.get("Body", {}).get("stkCallback", {})
    items = {i.get("Name"): i.get("Value") for i in cb.get("CallbackMetadata", {}).get("Item", [])}
    return {
        "checkout_request_id": cb.get("CheckoutRequestID", ""),
        "ok": cb.get("ResultCode") == 0,
        "desc": cb.get("ResultDesc", ""),
        "amount": items.get("Amount"),
        "receipt": items.get("MpesaReceiptNumber", ""),
    }
