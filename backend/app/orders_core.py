"""Order rules shared by the customer, rider and admin routes."""
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import mpesa
from .config import get_settings
from .models import Order, Payment, StatusEvent, User

# Which status may follow which (admin can also cancel any order not yet delivered)
NEXT = {
    "booked": {"picked_up", "cancelled"},
    "picked_up": {"washing", "cancelled"},
    "washing": {"ready"},
    "ready": {"out_for_delivery"},
    "out_for_delivery": {"delivered", "ready"},
    "delivered": set(),
    "cancelled": set(),
}


def load_order(db: Session, order_id: int) -> Order:
    o = db.scalars(select(Order).where(Order.id == order_id).options(
        selectinload(Order.items), selectinload(Order.events), selectinload(Order.payments),
        selectinload(Order.area), selectinload(Order.customer), selectinload(Order.rider))
        .execution_options(populate_existing=True)).first()
    if not o:
        raise HTTPException(404, "Order not found")
    return o


def set_status(db: Session, o: Order, status: str, by: User | None, *, force: bool = False) -> None:
    if status == o.status:
        return
    if not force and status not in NEXT.get(o.status, set()):
        raise HTTPException(409, f"An order that is {o.status.replace('_', ' ')} can't move to {status.replace('_', ' ')}")
    if status == "washing" and not o.paid and not force:
        raise HTTPException(409, "Washing starts after the customer pays")
    if status == "delivered" and not o.paid:
        raise HTTPException(409, "This order isn't paid yet. Ask the customer to pay by M-Pesa first")
    o.status = status
    db.add(StatusEvent(order_id=o.id, status=status, by_user_id=by.id if by else None))


def mark_paid(db: Session, o: Order, pay: Payment, receipt: str = "") -> None:
    pay.status, pay.receipt = "success", receipt or pay.receipt
    if not o.paid:
        o.paid, o.paid_at = True, datetime.now(timezone.utc)
        if o.status == "picked_up":
            set_status(db, o, "washing", None)


def start_payment(db: Session, o: Order, phone: str) -> Payment:
    if o.paid:
        raise HTTPException(409, "This order is already paid")
    if not o.total:
        raise HTTPException(409, "The bill is ready after the rider weighs your laundry")
    pending = [p for p in o.payments if p.status == "pending"]
    recent = [p for p in pending if (datetime.now(timezone.utc) - _aware(p.created_at)).total_seconds() < 60]
    if recent:
        raise HTTPException(409, "A payment request was just sent. Check your phone for the M-Pesa prompt")
    try:
        res = mpesa.stk_push(phone, o.total, o.code, f"Laundry {o.code}")
    except mpesa.MpesaError as e:
        raise HTTPException(502, str(e))
    p = Payment(order_id=o.id, phone=phone, amount=o.total, checkout_request_id=res["checkout_request_id"],
                merchant_request_id=res["merchant_request_id"])
    db.add(p)
    db.commit()
    return p


def refresh_payment(db: Session, o: Order) -> None:
    """For a pending payment: in simulate mode succeed after 4 s; otherwise ask Safaricom after 20 s
    (in case the callback never arrived)."""
    pay = o.payments[-1] if o.payments else None
    if not pay or pay.status != "pending":
        return
    age = (datetime.now(timezone.utc) - _aware(pay.created_at)).total_seconds()
    if get_settings().mpesa_env == "simulate":
        if age >= 4:
            mark_paid(db, o, pay, "SIM" + pay.checkout_request_id[-7:].upper())
            db.commit()
        return
    if age >= 20:
        r = mpesa.stk_query(pay.checkout_request_id)
        if r and r["status"] == "success":
            mark_paid(db, o, pay)
        elif r:
            pay.status, pay.result_desc = "failed", r["desc"]
        db.commit()


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
