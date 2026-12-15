"""
Entry point of the FastAPI backend.

LEARN: FastAPI turns normal Python functions into HTTP endpoints.
The decorator @app.get("/health") means: when someone sends a GET request
to /health, run this function and return its result as JSON.
"""

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.chunking import chunk_text
from app.config import settings
from app.pdf_reader import InvalidPDFError, extract_text_from_pdf

app = FastAPI(
    title="AI Business Assistant API",
    description="RAG assistant that answers questions from a business's own documents.",
    version="0.1.0",
)

# LEARN: CORS = which websites are allowed to call this API from a browser.
# We only allow our own frontend. Allowing "*" (everyone) is a common
# security mistake - remember this one, interviewers like to ask about it.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    """Health check: lets us (and later, the hosting platform) know the API is alive."""
    return {"status": "ok", "environment": settings.environment}


@app.get("/version")
def version() -> dict:
    """Returns the current API version."""
    return {"version": app.version}


@app.post("/documents")
async def upload_document(file: UploadFile) -> dict:
    """
    Upload a PDF, read its text and cut it into chunks.

    LEARN: POST = the client SENDS data to the API (here: a file).
    GET only ASKS for data. UploadFile is FastAPI's object for an uploaded file.

    TODO (Ahmed - Day 2 challenge part 2). Steps:
      1. If file.content_type is not "application/pdf" -> raise HTTPException(status_code=400, ...)
      2. Read the bytes:  file_bytes = await file.read()
      3. Turn bytes into text with extract_text_from_pdf(...)
         If it raises InvalidPDFError -> raise HTTPException(status_code=400, ...)
      4. Cut the text with chunk_text(...)
      5. Return a dict with: filename, characters, num_chunks, preview (the first chunk)
    Run: pytest tests/test_documents.py -v
    """
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    file_bytes = await file.read()

    try:
        text = extract_text_from_pdf(file_bytes)
    except InvalidPDFError:
        raise HTTPException(status_code=400, detail="This file is not a valid PDF.")

    chunks = chunk_text(text)
    preview = chunks[0] if chunks else ""

    return {
        "filename": file.filename,
        "characters": len(text),
        "num_chunks": len(chunks),
        "preview": preview,
    }
