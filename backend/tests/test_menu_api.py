"""
Tests for the menu endpoints. The database and the AI are replaced by fakes.

Run only these tests:   pytest tests/test_menu_api.py -v
"""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.menu import MenuReadError
from app.rate_limit import menu_read_limiter
from app.security import hash_key

client = TestClient(app)
BAKERY_KEY = "bakery-owner-key-456"
BAKERY = {"id": 7, "slug": "sunrise-bakery", "name": "Sunrise Bakery", "admin_key_hash": hash_key(BAKERY_KEY)}
OWNER = {"X-Admin-Key": BAKERY_KEY}
MENU = "/businesses/sunrise-bakery/menu"

ITEMS = [
    {"id": 1, "name": "Egg tart", "category": "Pastries", "description": "", "price_sen": 320, "available": True, "published": True},
]


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    calls = {}
    find = lambda slug: BAKERY if slug == "sunrise-bakery" else None  # noqa: E731
    monkeypatch.setattr("app.security.get_business", find)
    monkeypatch.setattr("app.main.get_business", find)
    monkeypatch.setattr(settings, "admin_key", "platform-key")
    monkeypatch.setattr("app.main.list_menu", lambda business_id, public_only=False: ITEMS)
    monkeypatch.setattr("app.main.get_documents_text", lambda business_id: "Egg tart .... RM 3.20")

    def fake_replace(business_id, items):
        calls["drafts"] = (business_id, items)
        return len(items)

    def fake_update(business_id, item_id, changes):
        calls["update"] = (business_id, item_id, changes)
        return None if item_id == 999 else {**ITEMS[0], **changes}

    monkeypatch.setattr("app.main.replace_draft_menu", fake_replace)
    monkeypatch.setattr("app.main.update_menu_item", fake_update)
    monkeypatch.setattr("app.main.extract_menu", lambda text: [{"name": "Egg tart", "price_sen": 320, "category": "", "description": ""}])
    menu_read_limiter.reset()
    return calls


def test_owner_sees_the_menu_but_strangers_dont():
    assert client.get(MENU, headers=OWNER).status_code == 200
    assert client.get(MENU).status_code == 401


def test_public_menu_needs_no_key_and_hides_owner_fields():
    body = client.get(f"{MENU}/public").json()
    assert body[0]["name"] == "Egg tart"
    assert "published" not in body[0] and "available" not in body[0]


def test_reading_the_menu_saves_drafts_for_this_shop(fakes):
    response = client.post(f"{MENU}/read", headers=OWNER)
    assert response.json() == {"drafts": 1}
    assert fakes["drafts"][0] == BAKERY["id"]


def test_reading_the_menu_when_ai_fails_is_503(monkeypatch):
    def broken(text):
        raise MenuReadError("down")

    monkeypatch.setattr("app.main.extract_menu", broken)
    assert client.post(f"{MENU}/read", headers=OWNER).status_code == 503


def test_reading_the_menu_without_documents_is_422(monkeypatch):
    monkeypatch.setattr("app.main.get_documents_text", lambda business_id: "")
    assert client.post(f"{MENU}/read", headers=OWNER).status_code == 422


def test_reading_the_menu_is_rate_limited():
    for _ in range(5):
        assert client.post(f"{MENU}/read", headers=OWNER).status_code == 200
    assert client.post(f"{MENU}/read", headers=OWNER).status_code == 429


@pytest.mark.parametrize("price", [0, -100, 1_000_001, 4.5])
def test_bad_prices_are_refused(price):
    item = {"name": "Egg tart", "price_sen": price}
    assert client.post(MENU, json=item, headers=OWNER).status_code == 422


def test_marking_an_item_sold_out_sends_only_that_change(fakes):
    response = client.patch(f"{MENU}/1", json={"available": False}, headers=OWNER)
    assert response.json()["available"] is False
    assert fakes["update"] == (BAKERY["id"], 1, {"available": False})


def test_changing_an_unknown_item_is_404():
    assert client.patch(f"{MENU}/999", json={"price_sen": 500}, headers=OWNER).status_code == 404
