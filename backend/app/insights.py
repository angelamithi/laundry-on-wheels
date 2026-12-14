"""Business numbers for the admin dashboard, and AI insights built on them.

Only totals go to the AI model: never names, phone numbers, addresses or GPS pins."""
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .config import get_settings
from .geo import TZ, today_local
from .models import Area, Order, User

WEEK_LABELS = ["3 weeks ago", "2 weeks ago", "Last week", "This week"]
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def summary(db: Session) -> dict:
    """Aggregates for the last 4 weeks (28 days up to today), Nairobi time."""
    today = today_local()
    start = today - timedelta(days=27)
    since = datetime.combine(start, time.min, TZ)
    orders = db.scalars(select(Order).options(selectinload(Order.items), selectinload(Order.area))
                        .where(Order.created_at >= since, Order.status != "cancelled")).all()
    counties = [c for (c,) in db.execute(select(Area.county).distinct()).all()]

    def week(o: Order) -> int:
        d = o.created_at.astimezone(TZ).date()
        return max(0, min(3, 3 - (today - d).days // 7))

    def money(o: Order) -> int:
        return o.total or 0

    def block(rows) -> dict:
        billed = [o for o in rows if o.total]
        return {"orders": len(rows), "revenueKES": sum(money(o) for o in rows),
                "ordersByWeek": [sum(1 for o in rows if week(o) == i) for i in range(4)],
                "billedOrders": len(billed)}

    weeks = [{"week": WEEK_LABELS[i], "orders": sum(1 for o in orders if week(o) == i),
              "revenueKES": sum(money(o) for o in orders if week(o) == i)} for i in range(4)]
    by_area = defaultdict(list)
    for o in orders:
        by_area[o.area.name].append(o)
    areas = sorted(({"area": a, "county": rows[0].area.county, **block(rows)} for a, rows in by_area.items()),
                   key=lambda x: -x["orders"])
    by_service = defaultdict(lambda: {"orders": 0, "revenueKES": 0})
    for o in orders:
        for it in o.items:
            by_service[it.name]["orders"] += 1
        if o.items and o.total:
            main = max(o.items, key=lambda i: i.unit_price * i.qty).name
            by_service[main]["revenueKES"] += o.total
    services = sorted(({"service": k, **v} for k, v in by_service.items()), key=lambda x: -x["orders"])
    per_customer = Counter(o.customer_id for o in orders)
    billed = [o for o in orders if o.total]
    weighed = [o.weight_kg for o in orders if o.weight_kg]
    unpaid = [o for o in orders if o.total and not o.paid]
    riders = db.scalars(select(User).where(User.role == "rider", User.active.is_(True))).all()
    return {
        "period": f"{start.isoformat()} to {today.isoformat()} (last 4 weeks)",
        "totalOrders": len(orders),
        "revenueKES": sum(money(o) for o in orders),
        "avgOrderKES": round(sum(money(o) for o in billed) / len(billed)) if billed else 0,
        "avgKg": round(sum(weighed) / len(weighed), 1) if weighed else 0,
        "customers": len(per_customer),
        "repeatCustomers": sum(1 for n in per_customer.values() if n > 1),
        "weeks": weeks,
        "counties": [{"county": c, **block([o for o in orders if o.area.county == c])} for c in sorted(counties)],
        "areas": areas,
        "services": services,
        "ordersByWeekday": {DAY_NAMES[i]: sum(1 for o in orders if o.pickup_date.weekday() == i) for i in range(7)},
        "unpaid": {"orders": len(unpaid), "KES": sum(o.total or 0 for o in unpaid)},
        "activeRiders": len(riders),
        "riderCapacity": "about 15 stops a day per rider; each order needs 2 stops (pickup and delivery)",
        "operatingDaysPerWeek": 6,
    }


def local_insights(d: dict) -> list[dict]:
    """Plain rule-based insights, used when no AI key is set or the AI call fails."""
    out = []
    if not d["totalOrders"]:
        return [{"title": "No orders in the last 4 weeks yet",
                 "detail": "Insights appear once customers start booking.",
                 "action": "Share the app link in estate WhatsApp groups to get the first orders."}]
    if d["areas"]:
        g = max(d["areas"], key=lambda a: a["ordersByWeek"][3] - a["ordersByWeek"][0])
        out.append({"title": f"{g['area']} is growing fastest",
                    "detail": f"{g['ordersByWeek'][0]} orders three weeks ago, {g['ordersByWeek'][3]} this week.",
                    "action": f"Sign up another apartment block or estate in {g['area']}."})
    for c in d["counties"]:
        if c["county"] == "Kiambu" and d["totalOrders"]:
            share = round(c["orders"] / d["totalOrders"] * 100)
            out.append({"title": f"Kiambu County is {share}% of orders",
                        "detail": f"{c['orders']} of {d['totalOrders']} orders in the last 4 weeks.",
                        "action": "Watch Thika Road areas for a second weekly pickup day."})
    if d["customers"]:
        out.append({"title": f"{d['repeatCustomers']} of {d['customers']} customers ordered more than once",
                    "detail": "Repeat customers keep routes full and cheap.",
                    "action": "Offer a monthly subscription to customers with 3 or more orders."})
    last = d["weeks"][2]["orders"]
    cap = d["activeRiders"] * 15 * d["operatingDaysPerWeek"]
    if cap:
        load = round(last * 2 / cap * 100)
        out.append({"title": f"Riders were {load}% busy last week",
                    "detail": f"{last} orders = {last * 2} stops, for {d['activeRiders']} active rider(s).",
                    "action": "Plan another rider once this passes 80%." if load < 80 else "Add a rider now."})
    if d["unpaid"]["orders"]:
        out.append({"title": f"KES {d['unpaid']['KES']:,} is waiting for payment",
                    "detail": f"{d['unpaid']['orders']} weighed orders are not paid yet.",
                    "action": "Send M-Pesa reminders before these go out for delivery."})
    return out


INTRO = ("You are a business analyst for Laundry on Wheels, a laundry pickup and delivery start-up in "
         "Nairobi and Kiambu counties, Kenya. Amounts are in KES. Below is a JSON summary of its orders "
         "(weeks oldest first). It holds totals only.\n\n")


def _call_ai(prompt: str, max_tokens: int = 1200) -> str:
    s = get_settings()
    r = httpx.post("https://api.anthropic.com/v1/messages", timeout=60, headers={
        "x-api-key": s.anthropic_api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": s.ai_model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]})
    r.raise_for_status()
    return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")


def ai_insights(d: dict) -> dict:
    if not get_settings().anthropic_api_key:
        return {"source": "rules", "insights": local_insights(d)}
    prompt = INTRO + json.dumps(d) + (
        "\n\nGive the owner 4 or 5 insights they can act on this month: growth by area and county, services, "
        "repeat customers, rider capacity, unpaid bills, anything unusual. Use only numbers in the data. "
        'Reply with JSON only: {"insights":[{"title":"short headline with a number",'
        '"detail":"one or two plain sentences","action":"one concrete next step"}]}')
    try:
        text = _call_ai(prompt)
        m = re.search(r"\{.*\}", text, re.S)
        items = json.loads(m.group(0))["insights"] if m else []
        clean = [{k: str(i.get(k, ""))[:400] for k in ("title", "detail", "action")} for i in items[:6]]
        if clean:
            return {"source": "ai", "insights": clean}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        pass
    return {"source": "rules", "insights": local_insights(d)}


def ai_answer(d: dict, question: str) -> dict:
    if not get_settings().anthropic_api_key:
        return {"source": "none", "answer": "AI answers need an ANTHROPIC_API_KEY on the server. "
                                            "The insight cards above still work without it."}
    prompt = INTRO + json.dumps(d) + "\n\nQuestion from the owner: " + question + (
        "\n\nAnswer in plain English in under 150 words using the numbers above, then give one recommended "
        "action. If the data cannot answer it, say so. No markdown headings.")
    try:
        return {"source": "ai", "answer": _call_ai(prompt, 600).strip()}
    except httpx.HTTPError:
        return {"source": "error", "answer": "The AI could not answer just now. Try again in a minute."}
