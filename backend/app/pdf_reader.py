"""
PDF reader: turn the bytes of a PDF file into plain text.

LEARN: A PDF is not plain text. It's a file format that describes how a page
LOOKS (fonts, positions, images). The pypdf library reads that format and
gives us back the text on each page.

Limitation to remember (good interview point!): a scanned PDF is just a
picture of text, so pypdf finds no text in it. Reading those needs OCR
(Optical Character Recognition) - a possible future improvement.
"""

from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError


class InvalidPDFError(Exception):
    """Raised when the uploaded file is not a readable PDF."""


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Return all the text of the PDF, page by page, separated by blank lines."""
    try:
        # BytesIO makes the bytes behave like an open file, which PdfReader expects
        reader = PdfReader(BytesIO(file_bytes))
        pages_text = [page.extract_text() or "" for page in reader.pages]
    except (PdfReadError, ValueError) as error:
        # LEARN: we catch the library's error and raise OUR OWN error type.
        # The rest of the app only needs to know "this PDF is invalid",
        # not the details of pypdf. This is called "wrapping" an error.
        raise InvalidPDFError("Could not read this file as a PDF.") from error

    return "\n\n".join(text.strip() for text in pages_text if text.strip())
