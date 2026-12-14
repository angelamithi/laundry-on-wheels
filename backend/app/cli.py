"""Command-line tasks.

  python -m app.cli create-admin --name "Jane Doe" --phone 0712345678
      (asks for the password; or set ADMIN_PASSWORD)
  python -m app.cli demo-data
      Adds 4 weeks of sample customers and orders so you can try the dashboard.
      Refused when APP_ENV=production.
"""
import argparse
import getpass
import os
import random
from datetime import datetime, time, timedelta

from sqlalchemy import select

from .config import get_settings
from .db import Base, SessionLocal, engine
from .geo import SLOTS, TZ, today_local
from .models import Area, Order, OrderItem, Service, StatusEvent, User
from .pricing import bill
from .security import hash_password, normalize_phone
from .seed import ensure_seed


def create_admin(name: str, phone: str) -> None:
    pw = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Password (8+ characters): ")
    if len(pw) < 8:
        raise SystemExit("Password must be at least 8 characters")
    phone = normalize_phone(phone)
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.phone == phone))
        if u:
            u.role, u.password_hash, u.active = "admin", hash_password(pw), True
        else:
            db.add(User(name=name, phone=phone, password_hash=hash_password(pw), role="admin"))
        db.commit()
    print(f"Admin ready: {phone}")


def demo_data() -> None:
    if get_settings().is_production:
        raise SystemExit("demo-data is refused in production")
    rnd = random.Random(7)
    with SessionLocal() as db:
        areas = {a.name: a for a in db.scalars(select(Area)).all()}
        svcs = {s.code: s for s in db.scalars(select(Service)).all()}
        custs = []
        for i in range(40):
            phone = f"2547005{i:05d}"
            u = db.scalar(select(User).where(User.phone == phone))
            if not u:
                u = User(name=f"Demo customer {i + 1}", phone=phone, password_hash=hash_password("demo-pass-123"))
                db.add(u)
            custs.append(u)
        db.flush()
        base = {"Kilimani": 5, "Kileleshwa": 3, "Lavington": 2, "Westlands": 4, "South B": 1, "Langata": 1,
                "Karen": 1, "Embakasi": 1, "Roysambu": 5, "Kasarani": 4, "Kahawa Wendani": 2, "Ruiru": 3,
                "Ruaka": 2, "Kiambu Town": 1, "Kikuyu": 1, "Juja": 1, "Thika": 1}
        grow = {"Ruiru": 2, "Kahawa Wendani": 1, "Juja": 1, "Thika": 1, "Ruaka": 1}
        today = today_local()
        n = 0
        for w, count in enumerate([14, 17, 21, 26]):
            names = list(base)
            weights = [base[a] + grow.get(a, 0) * w for a in names]
            for _ in range(count):
                area = areas[rnd.choices(names, weights)[0]]
                ago = 7 * (3 - w) + rnd.randint(0, 6)
                d = today - timedelta(days=ago)
                created = datetime.combine(d, time(9), TZ) - timedelta(days=1)
                code = rnd.choices(["wash_fold", "wash_iron", "duvet", "shoes"], [58, 24, 10, 8])[0]
                s = svcs[code]
                qty = round(rnd.uniform(4, 12), 1) if s.unit == "kg" else rnd.randint(1, 3)
                o = Order(code=f"LW-D{rnd.randint(1000, 9999)}{n}", customer_id=rnd.choice(custs[:int(40 * rnd.random() ** 0.6) + 1]).id,
                          area_id=area.id, place="Demo address", lat=area.lat, lng=area.lng, loc_accuracy_m=10,
                          pickup_date=d, slot=rnd.choice(SLOTS), created_at=created)
                o.items.append(OrderItem(service_id=s.id, name=s.name, unit=s.unit, unit_price=s.price, qty=qty))
                done = ago > 3
                if ago >= 0:
                    weight = round(qty * rnd.uniform(0.9, 1.15), 1) if s.unit == "kg" else None
                    b = bill(o.items, weight)
                    o.weight_kg, o.subtotal, o.delivery_fee, o.total = weight, b["subtotal"], b["delivery_fee"], b["total"]
                    o.paid = done or rnd.random() < 0.6
                    o.status = "delivered" if done else ("washing" if o.paid else "picked_up")
                db.add(o)
                db.flush()
                db.add(StatusEvent(order_id=o.id, status=o.status, at=created))
                n += 1
        db.commit()
    print(f"Added {n} demo orders across Nairobi and Kiambu")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("create-admin")
    a.add_argument("--name", required=True)
    a.add_argument("--phone", required=True)
    sub.add_parser("demo-data")
    args = p.parse_args()
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        ensure_seed(db)
    if args.cmd == "create-admin":
        create_admin(args.name, args.phone)
    else:
        demo_data()
