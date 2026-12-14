"""Rider side: today's route, weighing at pickup, photo, payment request and delivery."""
import os
import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select, true
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..db import get_db
from ..geo import today_local
from ..models import Area, Order, User
from ..orders_core import load_order, refresh_payment, set_status, start_payment
from ..pricing import bill
from ..security import require
from ..serialize import order_out

router = APIRouter(prefix="/api/rider", tags=["rider"])
rider = require("rider", "admin")


def _zones(u: User) -> list[str]:
    return [z for z in u.zones.split(",") if z]


@router.get("/stops")
def stops(day: date | None = None, user: User = Depends(rider), db: Session = Depends(get_db)):
    """Pickups booked for the day plus deliveries that are ready, for orders assigned to this rider
    or unassigned in the rider's zones."""
    day = day or today_local()
    mine = or_(Order.rider_id == user.id,
               and_(Order.rider_id.is_(None), Area.zone.in_(_zones(user) or ["-"])))
    if user.role == "admin":
        mine = true()
    rows = db.scalars(select(Order).join(Area).where(mine, or_(
        and_(Order.status == "booked", Order.pickup_date == day),
        Order.status.in_(("ready", "out_for_delivery")))).order_by(Area.zone, Area.name, Order.slot)
        .options(selectinload(Order.items), selectinload(Order.events), selectinload(Order.payments),
                 selectinload(Order.area), selectinload(Order.customer), selectinload(Order.rider))).all()
    return {"date": day.isoformat(), "stops": [order_out(o, staff=True) for o in rows]}


def _get(db: Session, order_id: int, user: User) -> Order:
    o = load_order(db, order_id)
    if user.role != "admin" and o.rider_id not in (None, user.id):
        raise HTTPException(403, "This order is assigned to another rider")
    if user.role != "admin" and o.rider_id is None and o.area.zone not in _zones(user):
        raise HTTPException(403, "This order is outside your zones")
    return o


@router.get("/orders/{order_id}")
def get_one(order_id: int, user: User = Depends(rider), db: Session = Depends(get_db)):
    o = _get(db, order_id, user)
    refresh_payment(db, o)
    return order_out(load_order(db, order_id), staff=True)


class ItemCount(BaseModel):
    item_id: int
    qty: float = Field(gt=0, le=200)


class PickupIn(BaseModel):
    weight_kg: float | None = Field(default=None, gt=0, le=150)
    items: list[ItemCount] = []
    note: str = Field(default="", max_length=300)


@router.post("/orders/{order_id}/pickup")
def pickup(order_id: int, body: PickupIn, user: User = Depends(rider), db: Session = Depends(get_db)):
    o = _get(db, order_id, user)
    if o.status != "booked":
        raise HTTPException(409, "This order has already been picked up")
    counts = {c.item_id: c.qty for c in body.items}
    for it in o.items:
        if it.id in counts and it.unit != "kg":
            it.qty = float(int(counts[it.id]))
    has_kg = any(i.unit == "kg" for i in o.items)
    if has_kg and not body.weight_kg:
        raise HTTPException(422, "Enter the weight from the scale")
    o.weight_kg = round(body.weight_kg, 1) if has_kg else None
    b = bill(o.items, o.weight_kg)
    o.subtotal, o.delivery_fee, o.total = b["subtotal"], b["delivery_fee"], b["total"]
    o.rider_id = o.rider_id or (user.id if user.role == "rider" else None)
    o.rider_note = body.note.strip()
    set_status(db, o, "picked_up", user)
    db.commit()
    return order_out(load_order(db, order_id), staff=True)


ALLOWED = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/heic": ".heic"}


@router.post("/orders/{order_id}/photo")
async def photo(order_id: int, file: UploadFile = File(...), user: User = Depends(rider),
                db: Session = Depends(get_db)):
    o = _get(db, order_id, user)
    ext = ALLOWED.get(file.content_type or "")
    if not ext:
        raise HTTPException(415, "Upload a photo (JPG, PNG, WEBP or HEIC)")
    data = await file.read(8 * 1024 * 1024 + 1)
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "That photo is too large (8 MB maximum)")
    folder = os.path.join(get_settings().upload_dir, "orders")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{o.code}-{uuid.uuid4().hex[:8]}{ext}")
    with open(path, "wb") as f:
        f.write(data)
    o.photo_path = path
    db.commit()
    return {"ok": True}


@router.post("/orders/{order_id}/request-payment")
def request_payment(order_id: int, user: User = Depends(rider), db: Session = Depends(get_db)):
    o = _get(db, order_id, user)
    start_payment(db, o, o.customer.phone)
    return order_out(load_order(db, order_id), staff=True)


@router.post("/orders/{order_id}/start-delivery")
def start_delivery(order_id: int, user: User = Depends(rider), db: Session = Depends(get_db)):
    o = _get(db, order_id, user)
    set_status(db, o, "out_for_delivery", user)
    o.rider_id = o.rider_id or (user.id if user.role == "rider" else None)
    db.commit()
    return order_out(load_order(db, order_id), staff=True)


@router.post("/orders/{order_id}/deliver")
def deliver(order_id: int, user: User = Depends(rider), db: Session = Depends(get_db)):
    o = _get(db, order_id, user)
    refresh_payment(db, o)
    set_status(db, o, "delivered", user)
    db.commit()
    return order_out(load_order(db, order_id), staff=True)
