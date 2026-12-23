"""
Tests for reading PDFs and the POST /businesses/{slug}/documents upload endpoint.

Run only these tests:   pytest tests/test_documents.py -v
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.pdf_reader import extract_text_from_pdf
from app.security import hash_key

client = TestClient(app)
FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE_PDF = FIXTURES / "sunrise_bakery_faq.pdf"
NOT_A_PDF = FIXTURES / "not_a_pdf.txt"
ADMIN_KEY = "test-platform-key-123"      # YOUR master key (platform admin)
BAKERY_KEY = "test-bakery-owner-key-456"  # the bakery owner's own key
BAKERY = {"id": 1, "slug": "sunrise-bakery", "name": "Sunrise Bakery", "admin_key_hash": hash_key(BAKERY_KEY)}


@pytest.fixture(autouse=True)
def fake_ai_and_database(monkeypatch):
    """
    LEARN: "monkeypatch" swaps a real function for a fake one during a test.
    Upload tests check the endpoint's logic, so we replace Gemini and the
    database with fakes: fast, free, and no Docker needed.
    """
    saved = {}

    def fake_embed_documents(chunks):
        return [[0.0] * 768 for _ in chunks]

    def fake_save_document(business_id, filename, chunks, vectors, full_text=None):
        saved["business_id"] = business_id
        saved["filename"] = filename
        saved["num_chunks"] = len(chunks)
        return 1

    monkeypatch.setattr("app.main.embed_documents", fake_embed_documents)
    monkeypatch.setattr("app.main.save_document", fake_save_document)
    monkeypatch.setattr("app.main.use_trial", lambda business_id, counter, limit: True)
    monkeypatch.setattr(settings, "admin_key", ADMIN_KEY)
    # Fake database lookup: only "sunrise-bakery" exists.
    monkeypatch.setattr("app.security.get_business", lambda slug: BAKERY if slug == "sunrise-bakery" else None)
    return saved


# ---------- Part 1: the PDF reader (already written - these should pass) ----------

def test_pdf_reader_finds_the_text():
    text = extract_text_from_pdf(SAMPLE_PDF.read_bytes())
    assert "Opening hours" in text
    assert "Custom cakes" in text  # this is on page 2, so both pages were read


# ---------- Part 2: the upload endpoint (YOUR challenge) ----------

def upload(path: Path, content_type: str, key: str | None = BAKERY_KEY, slug: str = "sunrise-bakery"):
    """Helper: send a file to POST /businesses/{slug}/documents, like the admin page would."""
    headers = {"X-Admin-Key": key} if key is not None else {}
    with path.open("rb") as file:
        return client.post(
            f"/businesses/{slug}/documents",
            files={"file": (path.name, file, content_type)},
            headers=headers,
        )


def test_upload_pdf_returns_chunk_summary():
    response = upload(SAMPLE_PDF, "application/pdf")

    assert response.status_code == 200
    body = response.json()
    assert body["filename"] == "sunrise_bakery_faq.pdf"
    assert body["characters"] > 0
    assert body["num_chunks"] >= 1
    assert "Opening hours" in body["preview"]  # the first chunk's text
    assert body["document_id"] == 1


def test_upload_saves_the_chunks(fake_ai_and_database):
    upload(SAMPLE_PDF, "application/pdf")

    assert fake_ai_and_database["filename"] == "sunrise_bakery_faq.pdf"
    assert fake_ai_and_database["num_chunks"] >= 1


def test_upload_when_ai_is_down_returns_503(monkeypatch):
    def broken_embed(chunks):
        raise RuntimeError("503 high demand")

    monkeypatch.setattr("app.main.embed_documents", broken_embed)
    response = upload(SAMPLE_PDF, "application/pdf")

    assert response.status_code == 503


def test_upload_non_pdf_is_rejected():
    response = upload(NOT_A_PDF, "text/plain")

    assert response.status_code == 400
    assert "PDF" in response.json()["detail"]


def test_upload_fake_pdf_is_rejected():
    # A text file pretending to be a PDF (right content type, wrong content).
    # LEARN: never trust what the client SAYS a file is. Check the real content.
    response = upload(NOT_A_PDF, "application/pdf")

    assert response.status_code == 400


# ---------- Part 3: safety upgrades (YOUR challenge) ----------

def test_too_big_file_is_rejected():
    # LEARN: 10 * 1024 * 1024 bytes = 10 MB. We send 1 byte MORE than the limit.
    too_big = b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024)
    response = client.post(
        "/businesses/sunrise-bakery/documents",
        files={"file": ("huge.pdf", too_big, "application/pdf")},
        headers={"X-Admin-Key": BAKERY_KEY},
    )

    assert response.status_code == 413  # 413 = "Payload Too Large"
    assert "10 MB" in response.json()["detail"]


def test_pdf_without_text_is_rejected():
    # A real PDF, but with no text inside (like a scanned image).
    response = upload(FIXTURES / "scanned_no_text.pdf", "application/pdf")

    assert response.status_code == 422  # 422 = "I understood the file, but I can't use it"
    assert "no text" in response.json()["detail"].lower()


# ---------- Security: who can upload ----------

def test_upload_saves_to_the_right_business(fake_ai_and_database):
    upload(SAMPLE_PDF, "application/pdf")
    assert fake_ai_and_database["business_id"] == BAKERY["id"]


def test_upload_without_key_is_refused():
    response = upload(SAMPLE_PDF, "application/pdf", key=None)
    assert response.status_code == 401


def test_upload_with_wrong_key_is_refused():
    response = upload(SAMPLE_PDF, "application/pdf", key="guess123")
    assert response.status_code == 401


def test_platform_admin_can_upload_for_any_business():
    response = upload(SAMPLE_PDF, "application/pdf", key=ADMIN_KEY)
    assert response.status_code == 200


def test_upload_to_unknown_business_is_404():
    response = upload(SAMPLE_PDF, "application/pdf", slug="no-such-shop")
    assert response.status_code == 404


def test_owner_key_still_works_when_admin_key_is_not_set(monkeypatch):
    # No platform ADMIN_KEY = nobody is platform admin ("fail closed"),
    # but each shop's own key keeps working.
    monkeypatch.setattr(settings, "admin_key", "")
    assert upload(SAMPLE_PDF, "application/pdf", key=BAKERY_KEY).status_code == 200
    assert upload(SAMPLE_PDF, "application/pdf", key="").status_code == 401


def test_list_documents_needs_the_key(monkeypatch):
    monkeypatch.setattr("app.main.list_documents", lambda business_id: [{"id": 1, "filename": "faq.pdf"}])

    assert client.get("/businesses/sunrise-bakery/documents").status_code == 401
    response = client.get("/businesses/sunrise-bakery/documents", headers={"X-Admin-Key": BAKERY_KEY})
    assert response.status_code == 200
    assert response.json()[0]["filename"] == "faq.pdf"


def test_upload_when_trial_uploads_are_finished_is_402(monkeypatch):
    monkeypatch.setattr("app.main.use_trial", lambda business_id, counter, limit: False)
    response = upload(FIXTURES / "sunrise_bakery_faq.pdf", "application/pdf")
    assert response.status_code == 402
