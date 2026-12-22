"""
Tests for POST /businesses/{slug}/chat. Gemini and the database are replaced by fakes (monkeypatch),
so these tests are fast, free, and don't need Docker.

Run only these tests:   pytest tests/test_chat.py -v
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
CHAT_URL = "/businesses/sunrise-bakery/chat"


BAKERY = {"id": 7, "slug": "sunrise-bakery", "name": "Sunrise Bakery", "admin_key_hash": "x"}


def fake_get_business(slug):
    return BAKERY if slug == "sunrise-bakery" else None


@pytest.fixture
def fakes(monkeypatch):
    """Fake Gemini + fake database. `calls` records what our endpoint did."""
    calls = {}

    def fake_embed_query(question):
        calls["embedded"] = question
        return [0.1] * 768

    def fake_search_chunks(business_id, vector, k=3):
        calls["business_id"] = business_id
        calls["k"] = k
        return [
            ("Opening hours: Saturday 8am to 4pm", 0.82),  # good match
            ("Delivery costs 15,000 IDR", 0.55),           # ok match
            ("Allergies: we use nuts", 0.20),              # bad match -> must be ignored
        ]

    def fake_answer_question(question, context):
        calls["context"] = context
        return "On Saturday we are open from 8am to 4pm."

    monkeypatch.setattr("app.main.embed_query", fake_embed_query)
    monkeypatch.setattr("app.main.search_chunks", fake_search_chunks)
    monkeypatch.setattr("app.main.answer_question", fake_answer_question)
    monkeypatch.setattr("app.main.get_business", fake_get_business)
    return calls


def test_chat_returns_an_answer(fakes):
    response = client.post(CHAT_URL, json={"question": "When are you open on Saturday?"})

    assert response.status_code == 200
    assert response.json()["answer"] == "On Saturday we are open from 8am to 4pm."


def test_chat_embeds_the_question_and_searches_3_chunks(fakes):
    client.post(CHAT_URL, json={"question": "When are you open on Saturday?"})

    assert fakes["embedded"] == "When are you open on Saturday?"
    assert fakes["k"] == 3


def test_chat_ignores_bad_matches(fakes):
    response = client.post(CHAT_URL, json={"question": "When are you open on Saturday?"})

    assert fakes["context"] == ["Opening hours: Saturday 8am to 4pm", "Delivery costs 15,000 IDR"]
    assert response.json()["sources"] == fakes["context"]


def test_empty_question_is_rejected(fakes):
    response = client.post(CHAT_URL, json={"question": ""})
    assert response.status_code == 422


def test_very_long_question_is_rejected(fakes):
    response = client.post(CHAT_URL, json={"question": "a" * 501})
    assert response.status_code == 422


def test_chat_when_ai_is_down_returns_503(monkeypatch):
    def broken_embed_query(question):
        raise RuntimeError("503 high demand")

    monkeypatch.setattr("app.main.embed_query", broken_embed_query)
    monkeypatch.setattr("app.main.get_business", fake_get_business)
    response = client.post(CHAT_URL, json={"question": "When are you open?"})

    assert response.status_code == 503


def test_chat_searches_only_this_business(fakes):
    client.post(CHAT_URL, json={"question": "When are you open?"})
    assert fakes["business_id"] == BAKERY["id"]


def test_chat_with_unknown_business_is_404(fakes):
    response = client.post("/businesses/no-such-shop/chat", json={"question": "Hello?"})
    assert response.status_code == 404
