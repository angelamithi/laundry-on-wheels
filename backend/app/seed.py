"""Reference data that must exist: service areas and the price list. Safe to run on every start."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .geo import AREAS
from .models import Area, Service

SERVICES = [
    # code, name, unit, price KES, step, turnaround hours
    ("wash_fold", "Wash, dry & fold", "kg", 180, 1, 48),
    ("wash_iron", "Wash, dry & iron", "kg", 260, 1, 48),
    ("duvet", "Duvet", "item", 700, 1, 72),
    ("blanket", "Blanket", "item", 500, 1, 72),
    ("suit", "Suit dry cleaning", "item", 600, 1, 72),
    ("ironing", "Ironing", "item", 60, 5, 24),
    ("shoes", "Shoe washing", "pair", 350, 1, 48),
    ("curtains", "Curtains", "kg", 300, 1, 72),
]


def ensure_seed(db: Session) -> None:
    have = {a.name for a in db.scalars(select(Area)).all()}
    for name, county, zone, lat, lng in AREAS:
        if name not in have:
            db.add(Area(name=name, county=county, zone=zone, lat=lat, lng=lng))
    codes = {s.code for s in db.scalars(select(Service)).all()}
    for i, (code, name, unit, price, step, hours) in enumerate(SERVICES):
        if code not in codes:
            db.add(Service(code=code, name=name, unit=unit, price=price, step=step, turnaround_hours=hours, sort=i))
    db.commit()
