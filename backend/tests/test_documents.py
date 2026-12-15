"""
Tests for reading PDFs and the POST /documents upload endpoint.

Run only these tests:   pytest tests/test_documents.py -v
"""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.pdf_reader import extract_text_from_pdf

client = TestClient(app)
FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE_PDF = FIXTURES / "sunrise_bakery_faq.pdf"
NOT_A_PDF = FIXTURES / "not_a_pdf.txt"


# ---------- Part 1: the PDF reader (already written - these should pass) ----------

def test_pdf_reader_finds_the_text():
    text = extract_text_from_pdf(SAMPLE_PDF.read_bytes())
    assert "Opening hours" in text
    assert "Custom cakes" in text  # this is on page 2, so both pages were read


# ---------- Part 2: the upload endpoint (YOUR challenge) ----------

def upload(path: Path, content_type: str):
    """Helper: send a file to POST /documents, like a browser form would."""
    with path.open("rb") as file:
        return client.post(
            "/documents",
            files={"file": (path.name, file, content_type)},
        )


def test_upload_pdf_returns_chunk_summary():
    response = upload(SAMPLE_PDF, "application/pdf")

    assert response.status_code == 200
    body = response.json()
    assert body["filename"] == "sunrise_bakery_faq.pdf"
    assert body["characters"] > 0
    assert body["num_chunks"] >= 1
    assert "Opening hours" in body["preview"]  # the first chunk's text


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
        "/documents",
        files={"file": ("huge.pdf", too_big, "application/pdf")},
    )

    assert response.status_code == 413  # 413 = "Payload Too Large"
    assert "10 MB" in response.json()["detail"]


def test_pdf_without_text_is_rejected():
    # A real PDF, but with no text inside (like a scanned image).
    response = upload(FIXTURES / "scanned_no_text.pdf", "application/pdf")

    assert response.status_code == 422  # 422 = "I understood the file, but I can't use it"
    assert "no text" in response.json()["detail"].lower()
