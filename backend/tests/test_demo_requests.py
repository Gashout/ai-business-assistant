"""
Tests for the "Book a demo" form. The database is replaced by fakes.

Run only these tests:   pytest tests/test_demo_requests.py -v
"""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.rate_limit import demo_limiter

client = TestClient(app)
ADMIN_KEY = "test-platform-key-123"
DEMO = {"name": "Mei Ling", "email": "mei@example.com", "phone": "+60 12 345 6789", "business_slug": "nasi-lemak-corner"}


@pytest.fixture
def saved(monkeypatch):
    rows = []

    def fake_save(name, email, phone, business_slug, message):
        rows.append({"name": name, "email": email, "phone": phone, "business_slug": business_slug})
        return len(rows)

    monkeypatch.setattr("app.main.save_demo_request", fake_save)
    monkeypatch.setattr("app.main.list_demo_requests", lambda: rows)
    monkeypatch.setattr(settings, "admin_key", ADMIN_KEY)
    demo_limiter.reset()
    return rows


def test_anyone_can_book_a_demo(saved):
    response = client.post("/demo-requests", json=DEMO)

    assert response.status_code == 201
    assert saved[0]["email"] == "mei@example.com"


def test_demo_needs_name_and_email(saved):
    assert client.post("/demo-requests", json={"name": "Mei"}).status_code == 422
    assert client.post("/demo-requests", json={**DEMO, "email": "nope"}).status_code == 422


def test_demo_form_is_rate_limited(saved):
    for _ in range(5):
        assert client.post("/demo-requests", json=DEMO).status_code == 201
    assert client.post("/demo-requests", json=DEMO).status_code == 429


def test_only_the_platform_admin_reads_demo_requests(saved):
    client.post("/demo-requests", json=DEMO)
    assert client.get("/demo-requests").status_code == 401
    response = client.get("/demo-requests", headers={"X-Admin-Key": ADMIN_KEY})
    assert response.json()[0]["name"] == "Mei Ling"
