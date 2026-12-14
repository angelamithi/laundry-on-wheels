"""Admin web dashboard: numbers, AI insights, orders, riders, prices, areas."""
import os
import time
from datetime import date, datetime, time as dtime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import insights
from ..db import get_db
from ..geo import TZ, ZONE_DAYS
from ..models import STATUSES, Area, Order, Service, User
from ..orders_core import load_order, set_status
from ..security import hash_password, normalize_phone, require
from ..serialize import order_out, service_out, user_out

router = APIRouter(prefix="/api/admin", tags=["admin"])
admin = require("admin")


@router.get("/summary")
def summary(user: User = Depends(admin), db: Session = Depends(get_db)):
    d = insights.summary(db)
    open_orders = db.scalar(select(func.count()).select_from(Order).where(
        Order.status.notin_(("delivered", "cancelled"))))
    return {**d, "openOrders": open_orders}


_ai_calls: dict[int, list[float]] = {}


def _ai_limit(user: User) -> None:
    recent = [t for t in _ai_calls.get(user.id, []) if t > time.time() - 3600]
    if len(recent) >= 30:
        raise HTTPException(429, "AI limit reached (30 an hour). Try again later")
    _ai_calls[user.id] = recent + [time.time()]


@router.post("/insights")
def ai_insights(user: User = Depends(admin), db: Session = Depends(get_db)):
    _ai_limit(user)
    return insights.ai_insights(insights.summary(db))


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.post("/ask")
def ask(body: Ask, user: User = Depends(admin), db: Session = Depends(get_db)):
    _ai_limit(user)
    return insights.ai_answer(insights.summary(db), body.question.strip())


@router.get("/orders")
def orders(status: str | None = None, county: str | None = None, q: str | None = None,
           date_from: date | None = None, limit: int = 200, user: User = Depends(admin),
           db: Session = Depends(get_db)):
    st = select(Order).join(Area).join(User, Order.customer_id == User.id)
    if status == "open":
        st = st.where(Order.status.notin_(("delivered", "cancelled")))
    elif status:
        st = st.where(Order.status == status)
    if county:
        st = st.where(Area.county == county)
    if q:
        like = f"%{q.strip()}%"
        st = st.where(or_(Order.code.ilike(like), User.name.ilike(like), User.phone.ilike(like), Area.name.ilike(like)))
    if date_from:
        st = st.where(Order.created_at >= datetime.combine(date_from, dtime.min, TZ))
    rows = db.scalars(st.order_by(Order.id.desc()).limit(min(limit, 500)).options(
        selectinload(Order.items), selectinload(Order.events), selectinload(Order.payments),
        selectinload(Order.area), selectinload(Order.customer), selectinload(Order.rider))).all()
    return [order_out(o, staff=True) for o in rows]


class OrderPatch(BaseModel):
    status: str | None = None
    rider_id: int | None = None
    unassign: bool = False


@router.patch("/orders/{order_id}")
def update_order(order_id: int, body: OrderPatch, user: User = Depends(admin), db: Session = Depends(get_db)):
    o = load_order(db, order_id)
    if body.rider_id is not None:
        r = db.get(User, body.rider_id)
        if not r or r.role != "rider" or not r.active:
            raise HTTPException(422, "Choose an active rider")
        o.rider_id = r.id
    if body.unassign:
        o.rider_id = None
    if body.status:
        if body.status not in STATUSES:
            raise HTTPException(422, "Unknown status")
        # Admin may move an order to any status, except marking unpaid orders delivered
        set_status(db, o, body.status, user, force=True)
    db.commit()
    return order_out(load_order(db, order_id), staff=True)


@router.post("/orders/{order_id}/mark-paid")
def mark_paid_manually(order_id: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    """For payments received outside the app (e.g. customer paid the till directly)."""
    o = load_order(db, order_id)
    if not o.total:
        raise HTTPException(409, "This order hasn't been weighed yet")
    o.paid, o.paid_at = True, datetime.now(TZ)
    if o.status == "picked_up":
        set_status(db, o, "washing", user)
    db.commit()
    return order_out(load_order(db, order_id), staff=True)


@router.get("/orders/{order_id}/photo")
def order_photo(order_id: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o or not o.photo_path or not os.path.exists(o.photo_path):
        raise HTTPException(404, "No photo for this order")
    return FileResponse(o.photo_path)


@router.get("/riders")
def riders(user: User = Depends(admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).where(User.role == "rider").order_by(User.name)).all()
    return [user_out(r) for r in rows]


class RiderIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str
    password: str = Field(min_length=8, max_length=72)
    zones: list[str] = []


def _zones(z: list[str]) -> str:
    bad = [x for x in z if x not in ZONE_DAYS]
    if bad:
        raise HTTPException(422, f"Unknown zone: {', '.join(bad)}")
    return ",".join(sorted(set(z)))


@router.post("/riders")
def add_rider(body: RiderIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    phone = normalize_phone(body.phone)
    if db.scalar(select(User).where(User.phone == phone)):
        raise HTTPException(409, "That phone number already has an account")
    r = User(name=body.name.strip(), phone=phone, password_hash=hash_password(body.password), role="rider",
             zones=_zones(body.zones))
    db.add(r)
    db.commit()
    return user_out(r)


class RiderPatch(BaseModel):
    zones: list[str] | None = None
    active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=72)


@router.patch("/riders/{rider_id}")
def edit_rider(rider_id: int, body: RiderPatch, user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(User, rider_id)
    if not r or r.role != "rider":
        raise HTTPException(404, "Rider not found")
    if body.zones is not None:
        r.zones = _zones(body.zones)
    if body.active is not None:
        r.active = body.active
    if body.password:
        r.password_hash = hash_password(body.password)
    db.commit()
    return user_out(r)


@router.get("/services")
def services(user: User = Depends(admin), db: Session = Depends(get_db)):
    return [service_out(s) for s in db.scalars(select(Service).order_by(Service.sort)).all()]


class ServicePatch(BaseModel):
    price: int | None = Field(default=None, ge=0, le=100000)
    active: bool | None = None
    name: str | None = Field(default=None, min_length=2, max_length=60)


@router.patch("/services/{service_id}")
def edit_service(service_id: int, body: ServicePatch, user: User = Depends(admin), db: Session = Depends(get_db)):
    s = db.get(Service, service_id)
    if not s:
        raise HTTPException(404, "Service not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(s, k, v)
    db.commit()
    return service_out(s)


@router.get("/areas")
def areas(user: User = Depends(admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Area).order_by(Area.county, Area.name)).all()
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return [{"id": a.id, "name": a.name, "county": a.county, "zone": a.zone, "active": a.active,
             "pickupDays": [days[d] for d in ZONE_DAYS[a.zone]]} for a in rows]
