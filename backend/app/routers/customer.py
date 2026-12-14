"""Customer side: price list, areas, location check, booking, tracking and paying."""
import random
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..db import get_db
from ..geo import SLOTS, ZONE_DAYS, nearest, pickup_days
from ..models import Area, Order, OrderItem, Service, StatusEvent, User
from ..orders_core import load_order, refresh_payment, set_status, start_payment
from ..security import normalize_phone, require
from ..serialize import order_out, service_out

router = APIRouter(prefix="/api", tags=["customer"])
customer = require("customer", "admin")


@router.get("/catalog")
def catalog(db: Session = Depends(get_db)):
    s = get_settings()
    areas = db.scalars(select(Area).where(Area.active.is_(True)).order_by(Area.county.desc(), Area.name)).all()
    counties: dict[str, list] = {}
    for a in areas:
        counties.setdefault(a.county, []).append({"id": a.id, "name": a.name, "zone": a.zone})
    services = db.scalars(select(Service).where(Service.active.is_(True)).order_by(Service.sort)).all()
    return {"services": [service_out(x) for x in services],
            "counties": [{"county": c, "areas": l} for c, l in counties.items()],
            "slots": list(SLOTS), "deliveryFee": s.delivery_fee, "freeDeliveryOver": s.free_delivery_over,
            "zoneDays": {z: list(d) for z, d in ZONE_DAYS.items()}}


class Locate(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


@router.post("/locate")
def locate(body: Locate, db: Session = Depends(get_db)):
    """Match a GPS position to the nearest service area, or refuse it if it's outside Nairobi/Kiambu."""
    found = nearest(db.scalars(select(Area)).all(), body.lat, body.lng)
    if not found or found[1] > get_settings().max_km_from_area:
        raise HTTPException(422, "This location is outside our service area. We serve Nairobi and Kiambu counties for now")
    a, km = found
    return {"area": {"id": a.id, "name": a.name, "county": a.county, "zone": a.zone}, "km": round(km, 1)}


@router.get("/slots")
def slots(area_id: int, db: Session = Depends(get_db)):
    a = db.get(Area, area_id)
    if not a or not a.active:
        raise HTTPException(404, "Area not found")
    days = pickup_days(a.zone)
    cap = get_settings().slot_capacity
    taken = dict(((d, sl), n) for d, sl, n in db.execute(
        select(Order.pickup_date, Order.slot, func.count()).join(Area).where(
            Area.zone == a.zone, Order.pickup_date.in_(days), Order.status != "cancelled")
        .group_by(Order.pickup_date, Order.slot)).all())
    return {"zone": a.zone, "days": [{"date": d.isoformat(), "slots": [
        {"slot": sl, "left": max(0, cap - taken.get((d, sl), 0))} for sl in SLOTS]} for d in days]}


class ItemIn(BaseModel):
    service_id: int
    qty: float = Field(gt=0, le=200)


class OrderIn(BaseModel):
    area_id: int
    place: str = Field(min_length=3, max_length=200)
    lat: float
    lng: float
    accuracy_m: int = Field(ge=0, le=5000)
    pickup_date: date
    slot: str
    items: list[ItemIn] = Field(min_length=1, max_length=12)
    notes: str = Field(default="", max_length=300)


def _new_code(db: Session) -> str:
    for _ in range(20):
        code = f"LW-{random.randint(10000, 99999)}"
        if not db.scalar(select(Order.id).where(Order.code == code)):
            return code
    raise HTTPException(500, "Could not create an order number. Try again")


@router.post("/orders")
def create_order(body: OrderIn, user: User = Depends(customer), db: Session = Depends(get_db)):
    s = get_settings()
    area = db.get(Area, body.area_id)
    if not area or not area.active:
        raise HTTPException(422, "Choose an area we serve")
    found = nearest(db.scalars(select(Area)).all(), body.lat, body.lng)
    if not found or found[1] > s.max_km_from_area:
        raise HTTPException(422, "Your pickup location is outside Nairobi and Kiambu counties. We can't collect there yet")
    if body.accuracy_m > 200:
        raise HTTPException(422, "Your location isn't precise enough. Turn on GPS (high accuracy) and try again")
    if body.slot not in SLOTS:
        raise HTTPException(422, "Choose a pickup time")
    if body.pickup_date not in pickup_days(area.zone):
        raise HTTPException(422, f"Pickups in {area.name} are on other days. Choose one of the days shown")
    n = db.scalar(select(func.count()).select_from(Order).join(Area).where(
        Area.zone == area.zone, Order.pickup_date == body.pickup_date, Order.slot == body.slot,
        Order.status != "cancelled"))
    if n >= s.slot_capacity:
        raise HTTPException(409, "That time is full. Choose another time or day")
    o = Order(code=_new_code(db), customer_id=user.id, area_id=area.id, place=body.place.strip(),
              lat=body.lat, lng=body.lng, loc_accuracy_m=body.accuracy_m, pickup_date=body.pickup_date,
              slot=body.slot, notes=body.notes.strip())
    for it in body.items:
        svc = db.get(Service, it.service_id)
        if not svc or not svc.active:
            raise HTTPException(422, "One of the services is no longer offered. Refresh and try again")
        qty = round(it.qty, 1) if svc.unit == "kg" else float(int(it.qty))
        o.items.append(OrderItem(service_id=svc.id, name=svc.name, unit=svc.unit, unit_price=svc.price, qty=qty))
    db.add(o)
    db.flush()
    db.add(StatusEvent(order_id=o.id, status="booked", by_user_id=user.id))
    db.commit()
    return order_out(load_order(db, o.id))


@router.get("/orders")
def my_orders(user: User = Depends(customer), db: Session = Depends(get_db)):
    rows = db.scalars(select(Order).where(Order.customer_id == user.id).order_by(Order.id.desc()).limit(50)
                      .options(selectinload(Order.items), selectinload(Order.events), selectinload(Order.payments),
                               selectinload(Order.area), selectinload(Order.rider))).all()
    return [order_out(o) for o in rows]


def _mine(db: Session, order_id: int, user: User) -> Order:
    o = load_order(db, order_id)
    if o.customer_id != user.id and user.role != "admin":
        raise HTTPException(404, "Order not found")
    return o


@router.get("/orders/{order_id}")
def get_order(order_id: int, user: User = Depends(customer), db: Session = Depends(get_db)):
    o = _mine(db, order_id, user)
    refresh_payment(db, o)
    return order_out(load_order(db, order_id))


class PayIn(BaseModel):
    phone: str | None = None


@router.post("/orders/{order_id}/pay")
def pay(order_id: int, body: PayIn, user: User = Depends(customer), db: Session = Depends(get_db)):
    o = _mine(db, order_id, user)
    phone = normalize_phone(body.phone) if body.phone else user.phone
    start_payment(db, o, phone)
    return order_out(load_order(db, order_id))


@router.post("/orders/{order_id}/cancel")
def cancel(order_id: int, user: User = Depends(customer), db: Session = Depends(get_db)):
    o = _mine(db, order_id, user)
    if o.status != "booked":
        raise HTTPException(409, "Only orders that haven't been picked up can be cancelled")
    set_status(db, o, "cancelled", user)
    db.commit()
    return order_out(load_order(db, order_id))
