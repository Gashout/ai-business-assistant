"""
Tests for embeddings and similarity. They NEVER call the real Gemini API.

LEARN: We use a FakeClient that behaves like Gemini's client but just returns
made-up numbers. Tests stay fast, free, and work without internet or an API key.
This is called "mocking" - every professional codebase does it.

Run only these tests:   pytest tests/test_embeddings.py -v
"""

import pytest

from app.embeddings import embed_documents, embed_query, format_document, format_query
from app.similarity import cosine_similarity, top_matches


# ---------- Your challenge: the labels ----------

def test_format_document():
    assert format_document("We open at 7am") == "title: none | text: We open at 7am"


def test_format_query():
    assert format_query("When are you open?") == "task: question answering | query: When are you open?"


# ---------- Embeddings with a fake Gemini client ----------

class FakeEmbedding:
    def __init__(self, values):
        self.values = values


class FakeResult:
    def __init__(self, embeddings):
        self.embeddings = embeddings


class FakeModels:
    def __init__(self):
        self.calls = []

    def embed_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        # one fake vector per text: [length of the text, 1.0]
        return FakeResult([FakeEmbedding([float(len(c.parts[0].text)), 1.0]) for c in contents])


class FakeClient:
    def __init__(self):
        self.models = FakeModels()


def test_embed_documents_returns_one_vector_per_chunk():
    client = FakeClient()
    vectors = embed_documents(["chunk one", "chunk two", "chunk three"], client=client)

    assert len(vectors) == 3
    sent = [c.parts[0].text for c in client.models.calls[0]["contents"]]
    assert sent[0] == "title: none | text: chunk one"  # the label was added


def test_embed_query_adds_the_query_label():
    client = FakeClient()
    embed_query("When are you open?", client=client)

    sent = client.models.calls[0]["contents"][0].parts[0].text
    assert sent.startswith("task: question answering | query: ")


def test_embed_nothing_makes_no_api_call():
    client = FakeClient()
    assert embed_documents([], client=client) == []
    assert client.models.calls == []  # we didn't pay for an empty request


# ---------- Similarity math ----------

def test_same_direction_scores_one():
    assert cosine_similarity([1, 2, 3], [2, 4, 6]) == pytest.approx(1.0)


def test_right_angle_scores_zero():
    assert cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)


def test_top_matches_returns_best_first():
    query = [1.0, 0.0]
    chunks = [[0.0, 1.0], [1.0, 0.1], [0.7, 0.7]]
    best = top_matches(query, chunks, k=2)

    assert [index for index, _ in best] == [1, 2]
