"""
Tests for chunk_text. These are the RULES - your code must make them pass.

LEARN: This is Test-Driven Development (TDD):
    1. Tests are written first (they fail - "red")
    2. You write the code until they pass ("green")
    3. Then you clean up the code, and the tests protect you ("refactor")

Run only these tests:   pytest tests/test_chunking.py -v
"""

import pytest

from app.chunking import chunk_text


def test_empty_text_returns_no_chunks():
    assert chunk_text("") == []
    assert chunk_text("    ") == []


def test_short_text_is_one_chunk():
    assert chunk_text("Hello world", chunk_size=50, overlap=5) == ["Hello world"]


def test_example_from_the_docstring():
    text = "abcdefghijklmnopqrst"
    assert chunk_text(text, chunk_size=10, overlap=3) == [
        "abcdefghij",
        "hijklmnopq",
        "opqrst",
    ]


def test_no_chunk_is_longer_than_chunk_size():
    text = "x" * 1234
    chunks = chunk_text(text, chunk_size=100, overlap=20)
    assert all(len(chunk) <= 100 for chunk in chunks)


def test_each_chunk_starts_with_end_of_previous_chunk():
    text = "The quick brown fox jumps over the lazy dog. " * 20
    overlap = 15
    chunks = chunk_text(text, chunk_size=80, overlap=overlap)
    for previous, current in zip(chunks, chunks[1:]):
        assert current.startswith(previous[-overlap:])


def test_no_text_is_lost():
    # If we glue the chunks back together (skipping the repeated overlap),
    # we must get the original text back exactly.
    text = "Our shop opens at 9am and closes at 6pm on weekdays. " * 30
    overlap = 25
    chunks = chunk_text(text, chunk_size=120, overlap=overlap)
    rebuilt = chunks[0] + "".join(chunk[overlap:] for chunk in chunks[1:])
    assert rebuilt == text


def test_overlap_must_be_smaller_than_chunk_size():
    with pytest.raises(ValueError):
        chunk_text("some text", chunk_size=10, overlap=10)
