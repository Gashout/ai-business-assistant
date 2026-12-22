"""
Tests for creating businesses (POST /businesses) and reading public info.
The database is replaced by fakes, so no Docker is needed.

Run only these tests:   pytest tests/test_businesses.py -v
"""

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.rate_limit import signup_limiter
from app.security import hash_key

client = TestClient(app)
ADMIN_KEY = "test-platform-key-123"


@pytest.fixture
def fake_db(monkeypatch):
    """A tiny in-memory 'database' of businesses."""
    businesses = {}

    def fake_create_business(slug, name, admin_key_hash, plan="active", contact_email=None):
        if slug in businesses:
            raise psycopg.errors.UniqueViolation("duplicate")
        businesses[slug] = {
            "id": len(businesses) + 1,
            "slug": slug,
            "name": name,
            "admin_key_hash": admin_key_hash,
            "plan": plan,
            "contact_email": contact_email,
            "messages_used": 0,
        }
        return businesses[slug]

    monkeypatch.setattr("app.main.create_business", fake_create_business)
    monkeypatch.setattr("app.main.get_business", lambda slug: businesses.get(slug))
    monkeypatch.setattr(settings, "admin_key", ADMIN_KEY)
    signup_limiter.reset()  # each test starts with a fresh rate limit
    return businesses


def create(slug="house-of-taipei", name="House of Taipei", key=ADMIN_KEY):
    headers = {"X-Admin-Key": key} if key else {}
    return client.post("/businesses", json={"slug": slug, "name": name}, headers=headers)


def test_platform_admin_creates_a_business_and_gets_its_key_once(fake_db):
    response = create()

    assert response.status_code == 201
    body = response.json()
    assert body["slug"] == "house-of-taipei"
    assert len(body["admin_key"]) > 30  # a long random key for the owner


def test_only_the_key_hash_is_stored_never_the_key(fake_db):
    key = create().json()["admin_key"]
    stored = fake_db["house-of-taipei"]["admin_key_hash"]

    assert stored != key            # the real key is NOT in the database
    assert stored == hash_key(key)  # only its fingerprint is


def test_creating_a_business_needs_the_platform_key(fake_db):
    assert create(key=None).status_code == 401
    assert create(key="guess").status_code == 401


def test_duplicate_slug_is_409(fake_db):
    create()
    assert create().status_code == 409


def test_bad_slug_is_rejected(fake_db):
    # Only lowercase letters, numbers and dashes are allowed in web addresses.
    assert create(slug="House Of Taipei!").status_code == 422


def test_public_info_never_shows_the_key_hash(fake_db):
    create()
    body = client.get("/businesses/house-of-taipei").json()

    assert body["slug"] == "house-of-taipei" and body["name"] == "House of Taipei"
    assert "admin_key_hash" not in body and "admin_key" not in body


def test_unknown_business_is_404(fake_db):
    assert client.get("/businesses/nope").status_code == 404


# ---------------------------------------------------------------------------
# Self-service sign-up (free trial)
# ---------------------------------------------------------------------------

def signup(slug="nasi-lemak-corner", name="Nasi Lemak Corner", email="owner@example.com"):
    return client.post("/signup", json={"slug": slug, "name": name, "email": email})


def test_anyone_can_sign_up_without_a_key_and_gets_a_trial(fake_db):
    response = signup()

    assert response.status_code == 201
    assert len(response.json()["admin_key"]) > 30
    assert fake_db["nasi-lemak-corner"]["plan"] == "trial"
    assert fake_db["nasi-lemak-corner"]["contact_email"] == "owner@example.com"


def test_signup_with_a_taken_link_is_409(fake_db):
    signup()
    assert signup().status_code == 409


def test_signup_needs_a_real_looking_email(fake_db):
    assert signup(email="not-an-email").status_code == 422


def test_signup_is_rate_limited(fake_db):
    for number in range(3):
        assert signup(slug=f"shop-{number}").status_code == 201
    assert signup(slug="shop-4").status_code == 429  # the 4th in one hour is refused


def test_public_info_shows_trial_answers_left_but_not_the_email(fake_db):
    signup()
    body = client.get("/businesses/nasi-lemak-corner").json()

    assert body["plan"] == "trial"
    assert body["messages_left"] == 3
    assert "contact_email" not in body and "email" not in body


def test_only_the_platform_admin_can_activate_a_shop(fake_db, monkeypatch):
    monkeypatch.setattr("app.main.activate_business", lambda slug: True)
    assert client.post("/businesses/nasi-lemak-corner/activate").status_code == 401
    response = client.post("/businesses/nasi-lemak-corner/activate", headers={"X-Admin-Key": ADMIN_KEY})
    assert response.json()["plan"] == "active"
