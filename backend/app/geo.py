"""Service areas in Nairobi and Kiambu counties, zone pickup days and distance checks."""
import math
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

# name, county, zone, lat, lng (approximate area centres)
AREAS = [
    ("Kilimani", "Nairobi", "A", -1.2900, 36.7840),
    ("Kileleshwa", "Nairobi", "A", -1.2810, 36.7800),
    ("Lavington", "Nairobi", "A", -1.2780, 36.7690),
    ("Westlands", "Nairobi", "A", -1.2660, 36.8030),
    ("Roysambu", "Nairobi", "B", -1.2180, 36.8890),
    ("Kasarani", "Nairobi", "B", -1.2210, 36.8970),
    ("South B", "Nairobi", "D", -1.3110, 36.8360),
    ("Langata", "Nairobi", "D", -1.3530, 36.7550),
    ("Karen", "Nairobi", "D", -1.3190, 36.7070),
    ("Embakasi", "Nairobi", "D", -1.3230, 36.8930),
    ("Ruiru", "Kiambu", "B", -1.1460, 36.9600),
    ("Kahawa Wendani", "Kiambu", "B", -1.1960, 36.9310),
    ("Ruaka", "Kiambu", "C", -1.2050, 36.7810),
    ("Kiambu Town", "Kiambu", "C", -1.1714, 36.8356),
    ("Kikuyu", "Kiambu", "E", -1.2460, 36.6630),
    ("Juja", "Kiambu", "E", -1.1010, 37.0140),
    ("Thika", "Kiambu", "E", -1.0333, 37.0693),
    ("Limuru", "Kiambu", "E", -1.1140, 36.6420),
]

# Pickup weekdays per zone (Mon=0 ... Sun=6)
ZONE_DAYS = {"A": (0, 2, 4), "B": (1, 3, 5), "C": (1, 4), "D": (0, 3), "E": (2, 5)}
SLOTS = ("08:00-10:00", "10:00-12:00", "14:00-16:00", "16:00-18:00")
TZ = ZoneInfo("Africa/Nairobi")


def today_local() -> date:
    return datetime.now(TZ).date()


def km_between(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest(areas, lat: float, lng: float):
    """Return (area, km) for the closest active area."""
    best = None
    for a in areas:
        if not a.active:
            continue
        d = km_between(lat, lng, a.lat, a.lng)
        if best is None or d < best[1]:
            best = (a, d)
    return best


def pickup_days(zone: str, start: date | None = None, count: int = 6) -> list[date]:
    start = start or today_local()
    days, d = [], start + timedelta(days=1)
    while len(days) < count and d < start + timedelta(days=30):
        if d.weekday() in ZONE_DAYS.get(zone, ()):
            days.append(d)
        d += timedelta(days=1)
    return days
