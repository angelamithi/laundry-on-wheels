"""Bills: estimate at booking, final bill after the rider weighs the bag."""
from .config import get_settings


def bill(items, weight_kg: float | None = None) -> dict:
    """items: objects with unit, unit_price, qty. With weight_kg, the weighed kg is shared
    across kg services in proportion to the customer's estimates."""
    s = get_settings()
    kg_items = [i for i in items if i.unit == "kg"]
    est_kg = sum(i.qty for i in kg_items)
    subtotal = 0.0
    for i in items:
        if i.unit == "kg" and weight_kg is not None and est_kg > 0:
            subtotal += i.unit_price * weight_kg * (i.qty / est_kg)
        else:
            subtotal += i.unit_price * i.qty
    subtotal = int(round(subtotal))
    fee = 0 if subtotal == 0 or subtotal >= s.free_delivery_over else s.delivery_fee
    return {"subtotal": subtotal, "delivery_fee": fee, "total": subtotal + fee}
