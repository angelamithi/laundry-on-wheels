"""End-to-end flow: customer books with GPS, rider weighs, customer pays by M-Pesa, delivery, admin views."""
import os
import tempfile
from datetime import datetime, timedelta, timezone

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_tmp}/test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["MPESA_ENV"] = "simulate"
os.environ["MPESA_CALLBACK_TOKEN"] = "test-callback-token-123456789"
os.environ.pop("ANTHROPIC_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Payment  # noqa: E402

KILIMANI = (-1.2905, 36.7850)


@pytest.fixture(scope="module")
def c():
    Base.metadata.drop_all(engine)  # start from an empty database
    with TestClient(app) as client:
        yield client


def h(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def admin_token(c):
    from app.cli import create_admin
    os.environ["ADMIN_PASSWORD"] = "admin-pass-123"
    create_admin("Owner", "0700000001")
    return c.post("/api/auth/login", json={"phone": "0700000001", "password": "admin-pass-123"}).json()["token"]


def test_signup_validation(c):
    assert c.post("/api/auth/signup", json={"name": "A", "phone": "123", "password": "short"}).status_code == 422
    r = c.post("/api/auth/signup", json={"name": "Wanjiru", "phone": "0712 345 678", "password": "secret-pass"})
    assert r.status_code == 200 and r.json()["user"]["phone"] == "254712345678"
    assert c.post("/api/auth/signup", json={"name": "Wanjiru K", "phone": "+254712345678", "password": "secret-pass"}).status_code == 409
    assert c.post("/api/auth/login", json={"phone": "0712345678", "password": "wrong-pass"}).status_code == 401


def test_catalog_and_location(c):
    cat = c.get("/api/catalog").json()
    assert {x["county"] for x in cat["counties"]} == {"Nairobi", "Kiambu"}
    assert any(s["code"] == "shoes" and s["unit"] == "pair" for s in cat["services"])
    assert c.post("/api/locate", json={"lat": KILIMANI[0], "lng": KILIMANI[1]}).json()["area"]["name"] == "Kilimani"
    assert c.post("/api/locate", json={"lat": -0.3031, "lng": 36.0800}).status_code == 422  # Nakuru


def test_full_order_flow(c, admin_token):
    cust = c.post("/api/auth/login", json={"phone": "0712345678", "password": "secret-pass"}).json()["token"]
    cat = c.get("/api/catalog").json()
    svc = {s["code"]: s for s in cat["services"]}
    area = next(a for co in cat["counties"] for a in co["areas"] if a["name"] == "Kilimani")
    day = c.get("/api/slots", params={"area_id": area["id"]}).json()["days"][0]["date"]
    body = {"area_id": area["id"], "place": "Riverside Apts, Block C 4", "lat": KILIMANI[0], "lng": KILIMANI[1],
            "accuracy_m": 12, "pickup_date": day, "slot": "10:00-12:00",
            "items": [{"service_id": svc["wash_fold"]["id"], "qty": 6}, {"service_id": svc["shoes"]["id"], "qty": 2}]}
    # location required and must be in the service area
    assert c.post("/api/orders", json={**body, "lat": -0.3031, "lng": 36.08}, headers=h(cust)).status_code == 422
    assert c.post("/api/orders", json={**body, "accuracy_m": 900}, headers=h(cust)).status_code == 422
    o = c.post("/api/orders", json=body, headers=h(cust)).json()
    assert o["status"] == "booked" and o["estimate"]["total"] == 6 * 180 + 2 * 350

    # admin creates a rider for zone A
    r = c.post("/api/admin/riders", json={"name": "Joseph", "phone": "0711111111", "password": "rider-pass-1",
                                          "zones": ["A"]}, headers=h(admin_token))
    assert r.status_code == 200
    rider = c.post("/api/auth/login", json={"phone": "0711111111", "password": "rider-pass-1"}).json()["token"]
    stops = c.get("/api/rider/stops", params={"day": day}, headers=h(rider)).json()["stops"]
    assert [s["code"] for s in stops] == [o["code"]] and stops[0]["customer"]["name"] == "Wanjiru"
    # customers can't use rider routes
    assert c.get("/api/rider/stops", headers=h(cust)).status_code == 403

    # can't pay before weighing; rider weighs 7.5 kg
    assert c.post(f"/api/orders/{o['id']}/pay", json={}, headers=h(cust)).status_code == 409
    w = c.post(f"/api/rider/orders/{o['id']}/pickup", json={"weight_kg": 7.5}, headers=h(rider)).json()
    assert w["bill"]["total"] == round(7.5 * 180) + 700 and w["status"] == "picked_up"
    ph = c.post(f"/api/rider/orders/{o['id']}/photo", files={"file": ("bag.jpg", b"\xff\xd8fake", "image/jpeg")},
                headers=h(rider))
    assert ph.status_code == 200

    # delivery is blocked until paid
    assert c.post(f"/api/admin/orders/{o['id']}", headers=h(admin_token)).status_code == 405
    p = c.post(f"/api/orders/{o['id']}/pay", json={}, headers=h(cust)).json()
    assert p["payment"]["status"] == "pending"
    with SessionLocal() as db:  # pretend 5 seconds passed (simulate mode confirms after 4 s)
        pay = db.query(Payment).filter_by(order_id=o["id"]).one()
        pay.created_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.commit()
    got = c.get(f"/api/orders/{o['id']}", headers=h(cust)).json()
    assert got["paid"] and got["status"] == "washing"

    c.patch(f"/api/admin/orders/{o['id']}", json={"status": "ready"}, headers=h(admin_token))
    assert c.post(f"/api/rider/orders/{o['id']}/start-delivery", headers=h(rider)).json()["status"] == "out_for_delivery"
    assert c.post(f"/api/rider/orders/{o['id']}/deliver", headers=h(rider)).json()["status"] == "delivered"

    s = c.get("/api/admin/summary", headers=h(admin_token)).json()
    assert s["totalOrders"] == 1 and s["counties"][1]["county"] == "Nairobi"
    ins = c.post("/api/admin/insights", headers=h(admin_token)).json()
    assert ins["source"] == "rules" and ins["insights"]
    assert c.get("/api/admin/summary", headers=h(cust)).status_code == 403


def test_mpesa_callback(c, admin_token):
    cust = c.post("/api/auth/signup", json={"name": "Brian", "phone": "0722000002", "password": "secret-pass"}).json()["token"]
    cat = c.get("/api/catalog").json()
    area = next(a for co in cat["counties"] for a in co["areas"] if a["name"] == "Ruiru")
    day = c.get("/api/slots", params={"area_id": area["id"]}).json()["days"][0]["date"]
    o = c.post("/api/orders", headers=h(cust), json={
        "area_id": area["id"], "place": "Membley Estate 88", "lat": -1.147, "lng": 36.961, "accuracy_m": 8,
        "pickup_date": day, "slot": "08:00-10:00", "items": [{"service_id": cat["services"][2]["id"], "qty": 1}]}).json()
    c.post(f"/api/rider/orders/{o['id']}/pickup", json={}, headers=h(admin_token))
    c.post(f"/api/orders/{o['id']}/pay", json={}, headers=h(cust))
    with SessionLocal() as db:
        cid = db.query(Payment).filter_by(order_id=o["id"]).one().checkout_request_id

    def cb(amount, code=0):
        return {"Body": {"stkCallback": {"MerchantRequestID": "x", "CheckoutRequestID": cid, "ResultCode": code,
                "ResultDesc": "ok", "CallbackMetadata": {"Item": [{"Name": "Amount", "Value": amount},
                {"Name": "MpesaReceiptNumber", "Value": "SLK12345"}]}}}}
    assert c.post("/api/payments/mpesa/callback/wrong-token", json=cb(900)).status_code == 404
    c.post("/api/payments/mpesa/callback/test-callback-token-123456789", json=cb(1))  # underpaid -> failed
    got = c.get(f"/api/orders/{o['id']}", headers=h(cust)).json()
    assert not got["paid"] and got["payment"]["status"] == "failed"
