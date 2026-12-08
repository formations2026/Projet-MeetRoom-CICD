def booking(room_id=1, start="2026-12-08T09:00:00", end="2026-12-08T10:00:00", **extra):
    data = {
        "room_id": room_id,
        "organizer": "Claire",
        "title": "Point projet",
        "start_at": start,
        "end_at": end,
    }
    data.update(extra)
    return data


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_can_be_forced_to_fail(client, monkeypatch):
    monkeypatch.setenv("FAIL_HEALTH", "1")
    assert client.get("/health").status_code == 503


def test_version_exposes_hostname(client):
    body = client.get("/version").json()
    assert body["version"] == "test"
    assert body["hostname"]


def test_seed_creates_three_rooms(client):
    rooms = client.get("/rooms").json()
    assert [r["name"] for r in rooms] == ["Salle Montréal", "Salle Québec", "Salle Gaspé"]


def test_create_room_and_reject_duplicate(client):
    r = client.post("/rooms", json={"name": "Salle Tadoussac", "capacity": 8})
    assert r.status_code == 201
    assert client.post("/rooms", json={"name": "Salle Tadoussac", "capacity": 8}).status_code == 409


def test_create_booking(client):
    r = client.post("/bookings", json=booking())
    assert r.status_code == 201
    assert r.json()["id"] > 0
    assert len(client.get("/bookings", params={"room_id": 1}).json()) == 1


def test_overlapping_booking_is_refused(client):
    client.post("/bookings", json=booking())
    r = client.post("/bookings", json=booking(start="2026-12-08T09:30:00", end="2026-12-08T11:00:00"))
    assert r.status_code == 409


def test_adjacent_booking_is_accepted(client):
    client.post("/bookings", json=booking())
    r = client.post("/bookings", json=booking(start="2026-12-08T10:00:00", end="2026-12-08T11:00:00"))
    assert r.status_code == 201


def test_invalid_range_is_refused(client):
    r = client.post("/bookings", json=booking(start="2026-12-08T10:00:00", end="2026-12-08T09:00:00"))
    assert r.status_code == 422


def test_unknown_room(client):
    assert client.post("/bookings", json=booking(room_id=999)).status_code == 404


def test_cancel_booking(client):
    booking_id = client.post("/bookings", json=booking()).json()["id"]
    assert client.delete(f"/bookings/{booking_id}").status_code == 204
    assert client.delete(f"/bookings/{booking_id}").status_code == 404


def test_ical_export(client):
    client.post("/bookings", json=booking())
    r = client.get("/bookings/export.ics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/calendar")
    assert "SUMMARY:Point projet" in r.text
