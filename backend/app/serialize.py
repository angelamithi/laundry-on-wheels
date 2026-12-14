from .config import get_settings
from .models import Order, Service, User
from .pricing import bill


def user_out(u: User) -> dict:
    return {"id": u.id, "name": u.name, "phone": u.phone, "role": u.role, "active": u.active,
            "zones": [z for z in u.zones.split(",") if z]}


def service_out(s: Service) -> dict:
    return {"id": s.id, "code": s.code, "name": s.name, "unit": s.unit, "price": s.price, "step": s.step,
            "turnaroundHours": s.turnaround_hours, "active": s.active}


def order_out(o: Order, *, staff: bool = False) -> dict:
    est = bill(o.items)
    pay = o.payments[-1] if o.payments else None
    out = {
        "id": o.id, "code": o.code, "status": o.status,
        "area": {"id": o.area.id, "name": o.area.name, "county": o.area.county, "zone": o.area.zone},
        "place": o.place, "lat": o.lat, "lng": o.lng, "accuracyM": o.loc_accuracy_m,
        "pickupDate": o.pickup_date.isoformat(), "slot": o.slot, "notes": o.notes,
        "items": [{"id": i.id, "name": i.name, "unit": i.unit, "unitPrice": i.unit_price, "qty": i.qty}
                  for i in o.items],
        "estimate": est, "weightKg": o.weight_kg,
        "bill": {"subtotal": o.subtotal, "deliveryFee": o.delivery_fee, "total": o.total} if o.total else None,
        "paid": o.paid, "paidAt": o.paid_at.isoformat() if o.paid_at else None,
        "payment": {"status": pay.status, "receipt": pay.receipt, "desc": pay.result_desc} if pay else None,
        "events": [{"status": e.status, "at": e.at.isoformat()} for e in o.events],
        "createdAt": o.created_at.isoformat(),
        "rider": {"name": o.rider.name, "phone": o.rider.phone} if o.rider else None,
        "hasPhoto": bool(o.photo_path),
        "mpesaSimulated": get_settings().mpesa_env == "simulate",
    }
    if staff:
        out["customer"] = {"name": o.customer.name, "phone": o.customer.phone}
        out["riderNote"] = o.rider_note
        out["riderId"] = o.rider_id
    return out
