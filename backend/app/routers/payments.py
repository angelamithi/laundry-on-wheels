"""M-Pesa calls this URL when a customer completes or cancels the STK prompt."""
import hmac
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import mpesa
from ..config import get_settings
from ..db import get_db
from ..models import Payment
from ..orders_core import load_order, mark_paid

router = APIRouter(prefix="/api/payments", tags=["payments"])
log = logging.getLogger("payments")


@router.post("/mpesa/callback/{token}")
async def callback(token: str, request: Request, db: Session = Depends(get_db)):
    # Daraja does not sign callbacks, so the URL carries a long secret and we only trust
    # callbacks that match a payment we started, for the amount we asked for.
    if not hmac.compare_digest(token, get_settings().mpesa_callback_token):
        raise HTTPException(404)
    try:
        data = mpesa.parse_callback(await request.json())
    except ValueError:
        return {"ResultCode": 0, "ResultDesc": "Accepted"}
    pay = db.scalar(select(Payment).where(Payment.checkout_request_id == data["checkout_request_id"]))
    if not pay or pay.status != "pending":
        return {"ResultCode": 0, "ResultDesc": "Accepted"}
    o = load_order(db, pay.order_id)
    if data["ok"] and data["amount"] is not None and int(float(data["amount"])) >= pay.amount:
        mark_paid(db, o, pay, data["receipt"])
    else:
        pay.status, pay.result_desc = "failed", data["desc"] or "Payment was not completed"
        if data["ok"]:
            log.warning("M-Pesa amount mismatch for %s: got %s, expected %s", o.code, data["amount"], pay.amount)
    db.commit()
    return {"ResultCode": 0, "ResultDesc": "Accepted"}
