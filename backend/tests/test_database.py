"""
Tests for the database layer. They use the separate "assistant_test" database
(see conftest.py) and are skipped if Docker's database isn't running.

Run only these tests:   pytest tests/test_database.py -v
"""

import pytest

from app.database import count_chunks, save_document, search_chunks
from app.embeddings import EMBEDDING_SIZE


def fake_vector(position: int) -> list[float]:
    """A vector pointing in one direction: all zeros except a 1.0 at `position`."""
    vector = [0.0] * EMBEDDING_SIZE
    vector[position] = 1.0
    return vector


def test_save_document_stores_every_chunk(clean_db):
    save_document("bakery.pdf", ["chunk A", "chunk B"], [fake_vector(0), fake_vector(1)])

    assert count_chunks() == 2


def test_search_returns_the_closest_chunk_first(clean_db):
    save_document(
        "bakery.pdf",
        ["opening hours", "delivery prices", "refund policy"],
        [fake_vector(0), fake_vector(1), fake_vector(2)],
    )

    results = search_chunks(fake_vector(1), k=2)

    assert results[0][0] == "delivery prices"
    assert results[0][1] == pytest.approx(1.0)  # same direction = perfect match
    assert len(results) == 2


def test_chunks_and_vectors_must_match(clean_db):
    with pytest.raises(ValueError):
        save_document("bad.pdf", ["only one chunk"], [fake_vector(0), fake_vector(1)])


def test_sql_injection_in_filename_is_stored_as_plain_text(clean_db):
    # LEARN (security): a hacker might name a file like this, hoping we run it as SQL.
    evil_name = "x'); DROP TABLE chunks; --"
    save_document(evil_name, ["chunk"], [fake_vector(0)])

    assert count_chunks() == 1  # the chunks table still exists - the attack did nothing
