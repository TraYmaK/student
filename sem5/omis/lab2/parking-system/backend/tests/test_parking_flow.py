"""End-to-end API tests for the main parking scenarios.

Run with: ``cd backend && .venv/bin/pytest -q``
"""

import uuid
from datetime import datetime, timedelta, timezone

from app.core.database import SessionLocal
from app.models import Booking
from app.models.enums import BookingStatus
from app.services.booking_service import BookingService
from tests.conftest import TEST_CARD, auth_headers


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _window(minutes_from_now: int = 2, duration_minutes: int = 60):
    now = datetime.now(timezone.utc)
    return now + timedelta(minutes=minutes_from_now), now + timedelta(
        minutes=minutes_from_now + duration_minutes
    )


def _free_spot(client, lot_id: int, start: datetime, end: datetime, *, charger=None):
    response = client.get(
        f"/api/parking/lots/{lot_id}/map",
        params={"start_time": _iso(start), "end_time": _iso(end)},
    )
    assert response.status_code == 200, response.text
    for zone in response.json()["zones"]:
        for spot in zone["spots"]:
            if spot["status"] != "free":
                continue
            if charger is not None and bool(spot["has_charger"]) != charger:
                continue
            return spot
    raise AssertionError("no free spot found for the requested interval")


def _create_booking(client, headers, spot_id, vehicle_id, start, end):
    response = client.post(
        "/api/bookings",
        headers=headers,
        json={
            "spot_id": spot_id,
            "vehicle_id": vehicle_id,
            "start_time": _iso(start),
            "end_time": _iso(end),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _pay(client, headers, booking_id):
    response = client.post(f"/api/bookings/{booking_id}/pay", headers=headers, json=TEST_CARD)
    assert response.status_code == 200, response.text
    return response.json()


def _default_vehicle(client, headers):
    me = client.get("/api/auth/me", headers=headers).json()
    return next(vehicle for vehicle in me["vehicles"] if vehicle["is_default"])


def test_guest_can_search_and_view_map_but_must_authenticate_to_book(client):
    lots = client.get("/api/parking/lots")
    assert lots.status_code == 200
    assert lots.json()

    start, end = _window()
    spot = _free_spot(client, 1, start, end, charger=False)
    map_response = client.get(
        "/api/parking/lots/1/map",
        params={"start_time": _iso(start), "end_time": _iso(end)},
    )
    assert map_response.status_code == 200

    quote = client.get(
        f"/api/parking/spots/{spot['id']}/quote",
        params={"start_time": _iso(start), "end_time": _iso(end)},
    )
    assert quote.status_code == 200
    assert quote.json()["available"] is True

    protected = client.post(
        "/api/bookings",
        json={
            "spot_id": spot["id"],
            "vehicle_id": 1,
            "start_time": _iso(start),
            "end_time": _iso(end),
        },
    )
    assert protected.status_code == 401


# --------------------------------------------------------------------- auth
def test_health_and_login(client):
    assert client.get("/api/health").json()["status"] == "ok"

    response = client.post(
        "/api/auth/login",
        json={"email": "driver@parkflow.by", "password": "driver123"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["user"]["role"] == "driver"
    assert payload["user"]["vehicles"]

    bad = client.post(
        "/api/auth/login",
        json={"email": "driver@parkflow.by", "password": "wrong-password"},
    )
    assert bad.status_code == 401


# --------------------------------------------------------- booking lifecycle
def test_booking_payment_entry_and_exit(client, driver_headers):
    start, end = _window()
    vehicle = _default_vehicle(client, driver_headers)
    spot = _free_spot(client, 1, start, end, charger=False)

    quote = client.get(
        f"/api/parking/spots/{spot['id']}/quote",
        params={"start_time": _iso(start), "end_time": _iso(end)},
    )
    assert quote.status_code == 200
    assert quote.json()["total_amount"] > 0

    booking = _create_booking(client, driver_headers, spot["id"], vehicle["id"], start, end)
    assert booking["status"] == "pending_payment"
    assert booking["hold_expires_at"]
    assert booking["qr_token"] is None

    paid = _pay(client, driver_headers, booking["id"])
    assert paid["status"] == "confirmed"
    assert paid["qr_token"]
    assert paid["paid_amount"] == paid["total_amount"]

    entry = client.post(
        "/api/access/entry", json={"qr_token": paid["qr_token"], "plate": paid["plate"]}
    )
    assert entry.status_code == 200, entry.text
    entry_payload = entry.json()
    assert entry_payload["allowed"] is True
    assert entry_payload["barrier"] == "open"
    assert entry_payload["access_type"] == "booking"

    active = client.get(f"/api/bookings/{booking['id']}", headers=driver_headers).json()
    assert active["status"] == "active"

    exit_response = client.post("/api/access/exit", json={"plate": paid["plate"]})
    assert exit_response.status_code == 200, exit_response.text
    exit_payload = exit_response.json()
    assert exit_payload["allowed"] is True
    assert exit_payload["reason"] == "session_closed"

    completed = client.get(f"/api/bookings/{booking['id']}", headers=driver_headers).json()
    assert completed["status"] == "completed"


def test_double_booking_is_rejected(client, driver_headers):
    start, end = _window(minutes_from_now=4)
    vehicle = _default_vehicle(client, driver_headers)
    spot = _free_spot(client, 2, start, end, charger=False)

    first = _create_booking(client, driver_headers, spot["id"], vehicle["id"], start, end)
    assert first["status"] == "pending_payment"

    suffix = uuid.uuid4().hex[:8]
    registration = client.post(
        "/api/auth/register",
        json={
            "email": f"driver-{suffix}@example.com",
            "password": "driver123",
            "full_name": "Второй Водитель",
        },
    )
    assert registration.status_code == 201, registration.text
    second_headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}

    second_vehicle = client.post(
        "/api/auth/me/vehicles",
        headers=second_headers,
        json={
            "plate": f"M{suffix[:6].upper()}-7",
            "brand": "Volkswagen",
            "vehicle_type": "car",
            "is_default": True,
        },
    )
    assert second_vehicle.status_code == 201, second_vehicle.text

    conflict = client.post(
        "/api/bookings",
        headers=second_headers,
        json={
            "spot_id": spot["id"],
            "vehicle_id": second_vehicle.json()["id"],
            "start_time": _iso(start),
            "end_time": _iso(end),
        },
    )
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "spot_busy"

    client.post(f"/api/bookings/{first['id']}/cancel", headers=driver_headers)


def test_cancel_paid_booking_creates_refund(client, driver_headers, admin_headers):
    start, end = _window(minutes_from_now=8)
    vehicle = _default_vehicle(client, driver_headers)
    spot = _free_spot(client, 3, start, end, charger=False)

    booking = _create_booking(client, driver_headers, spot["id"], vehicle["id"], start, end)
    paid = _pay(client, driver_headers, booking["id"])

    cancelled = client.post(
        f"/api/bookings/{booking['id']}/cancel", headers=driver_headers
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    transactions = client.get(
        "/api/admin/transactions?limit=200", headers=admin_headers
    ).json()
    refunds = [
        payment
        for payment in transactions
        if payment["payment_type"] == "refund" and payment["amount"] == -paid["total_amount"]
    ]
    assert refunds, "expected a refund transaction for the cancelled booking"


def test_admin_resolves_payment_dispute_with_refund(client, driver_headers, admin_headers):
    start, end = _window(minutes_from_now=10)
    vehicle = _default_vehicle(client, driver_headers)
    spot = _free_spot(client, 2, start, end, charger=False)
    booking = _create_booking(client, driver_headers, spot["id"], vehicle["id"], start, end)
    paid = _pay(client, driver_headers, booking["id"])

    transactions = client.get(
        "/api/admin/transactions?limit=200", headers=admin_headers
    ).json()
    charge = next(
        row for row in transactions
        if row["booking_id"] == booking["id"] and row["payment_type"] == "charge"
    )

    refund = client.post(
        f"/api/admin/transactions/{charge['id']}/refund", headers=admin_headers
    )
    assert refund.status_code == 200, refund.text
    assert refund.json()["payment_type"] == "refund"
    assert refund.json()["amount"] == -paid["total_amount"]

    duplicate = client.post(
        f"/api/admin/transactions/{charge['id']}/refund", headers=admin_headers
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "already_refunded"


def test_expired_hold_cannot_be_paid(client, driver_headers):
    start, end = _window(minutes_from_now=12)
    vehicle = _default_vehicle(client, driver_headers)
    spot = _free_spot(client, 1, start, end, charger=False)

    booking = _create_booking(client, driver_headers, spot["id"], vehicle["id"], start, end)

    db = SessionLocal()
    try:
        record = db.get(Booking, booking["id"])
        record.hold_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
        assert BookingService(db).expire_holds() >= 1
        db.refresh(record)
        assert record.status == BookingStatus.EXPIRED
    finally:
        db.close()

    payment = client.post(
        f"/api/bookings/{booking['id']}/pay", headers=driver_headers, json=TEST_CARD
    )
    assert payment.status_code == 409
    assert payment.json()["code"] == "hold_expired"


def test_overtime_blocks_exit_and_can_be_settled(client, driver_headers):
    start, end = _window(minutes_from_now=15)
    vehicle = _default_vehicle(client, driver_headers)
    spot = _free_spot(client, 2, start, end, charger=False)

    booking = _create_booking(client, driver_headers, spot["id"], vehicle["id"], start, end)
    paid = _pay(client, driver_headers, booking["id"])

    entry = client.post("/api/access/entry", json={"plate": paid["plate"]})
    assert entry.json()["allowed"] is True
    session_id = entry.json()["session"]["id"]

    # Simulate a car that stayed past the paid interval.
    from app.models import ParkingSession

    db = SessionLocal()
    try:
        record = db.get(Booking, booking["id"])
        record.end_time = datetime.now(timezone.utc) - timedelta(hours=1)
        session = db.get(ParkingSession, session_id)
        session.entry_time = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()
    finally:
        db.close()

    blocked = client.post("/api/access/exit", json={"plate": paid["plate"]})
    assert blocked.status_code == 200, blocked.text
    blocked_payload = blocked.json()
    assert blocked_payload["allowed"] is False
    assert blocked_payload["reason"] == "payment_required"
    assert blocked_payload["amount_due"] > 0

    settled = client.post(f"/api/access/sessions/{session_id}/settle")
    assert settled.status_code == 200, settled.text
    assert settled.json()["allowed"] is True
    assert settled.json()["reason"] == "debt_paid"

    completed = client.get(f"/api/bookings/{booking['id']}", headers=driver_headers).json()
    assert completed["status"] == "completed"


def test_ev_charging_is_added_to_bill(client, driver_headers):
    start, end = _window(minutes_from_now=18)
    me = client.get("/api/auth/me", headers=driver_headers).json()
    ev_vehicle = next(
        vehicle for vehicle in me["vehicles"] if vehicle["vehicle_type"] == "ev"
    )
    spot = _free_spot(client, 1, start, end, charger=True)

    booking = _create_booking(client, driver_headers, spot["id"], ev_vehicle["id"], start, end)
    paid = _pay(client, driver_headers, booking["id"])

    entry = client.post("/api/access/entry", json={"plate": paid["plate"]})
    assert entry.json()["allowed"] is True
    session_id = entry.json()["session"]["id"]

    started = client.post(f"/api/access/sessions/{session_id}/charging/start")
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "active"

    stopped = client.post(
        f"/api/access/sessions/{session_id}/charging/stop", json={"kwh": 10}
    )
    assert stopped.status_code == 200, stopped.text
    assert stopped.json()["kwh"] == 10
    assert stopped.json()["amount"] > 0

    blocked = client.post("/api/access/exit", json={"plate": paid["plate"]})
    assert blocked.json()["allowed"] is False
    assert blocked.json()["amount_due"] > 0

    settled = client.post(f"/api/access/sessions/{session_id}/settle")
    assert settled.status_code == 200
    assert settled.json()["allowed"] is True


def test_corporate_plate_enters_without_booking(client):
    entry = client.post("/api/access/entry", json={"plate": "1234TT-7"})
    assert entry.status_code == 200, entry.text
    payload = entry.json()
    assert payload["allowed"] is True
    assert payload["access_type"] == "corporate"

    again = client.post("/api/access/entry", json={"plate": "1234TT-7"})
    assert again.json()["allowed"] is False
    assert again.json()["reason"] == "already_inside"

    exit_response = client.post("/api/access/exit", json={"plate": "1234TT-7"})
    assert exit_response.json()["allowed"] is True


# ------------------------------------------------------------- operator/admin
def test_operator_overview(client, operator_headers):
    response = client.get("/api/operator/overview?lot_id=1", headers=operator_headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["spot_counts"]["total"] > 0
    assert len(payload["gates"]) >= 2
    assert "active_sessions" in payload


def test_operator_violation_is_visible_in_overview_and_resolved(client, operator_headers):
    created = client.post(
        "/api/operator/violations",
        json={
            "plate": "A123BC-7",
            "violation_type": "Несанкционированное занятие места",
            "description": "Проверка отображения нарушения",
            "fine_amount": 50,
        },
        headers=operator_headers,
    )
    assert created.status_code == 201, created.text
    violation_id = created.json()["id"]

    overview = client.get("/api/operator/overview?lot_id=1", headers=operator_headers)
    assert overview.status_code == 200
    assert violation_id in [item["id"] for item in overview.json()["violations"]]

    resolved = client.post(
        f"/api/operator/violations/{violation_id}/resolve", headers=operator_headers
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "resolved"


def test_admin_analytics(client, admin_headers):
    response = client.get("/api/admin/analytics", headers=admin_headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["currency"] == "BYN"
    assert payload["total_revenue"] >= 0
    assert payload["by_lot"]
    assert payload["daily"]

    forbidden = client.get("/api/admin/analytics", headers=auth_headers(
        client, "driver@parkflow.by", "driver123"
    ))
    assert forbidden.status_code == 403
