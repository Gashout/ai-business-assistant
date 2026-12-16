"""
Entry point of the FastAPI backend.

LEARN: FastAPI turns normal Python functions into HTTP endpoints.
The decorator @app.get("/health") means: when someone sends a GET request
to /health, run this function and return its result as JSON.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.chunking import chunk_text
from app.config import settings
from app.database import init_db, save_document
from app.embeddings import embed_documents
from app.pdf_reader import InvalidPDFError, extract_text_from_pdf


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    LEARN: code here runs ONCE when the server starts (before `yield`).
    We make sure the database tables exist before anyone uploads a PDF.
    """
    try:
        init_db()
    except Exception as error:
        print(f"[startup] Could not set up the database: {error}")
        print("[startup] Is Docker running? Try: docker compose up -d")
    yield


app = FastAPI(
    title="AI Business Assistant API",
    description="RAG assistant that answers questions from a business's own documents.",
    version="0.1.0",
    lifespan=lifespan,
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
    """Upload a PDF, read its text and cut it into chunks."""
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    file_bytes = await file.read()

    if len(file_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File is too big. The maximum size is 10 MB.")

    try:
        text = extract_text_from_pdf(file_bytes)
    except InvalidPDFError:
        raise HTTPException(status_code=400, detail="This file is not a valid PDF.")

    if not text.strip():
        raise HTTPException(status_code=422, detail="This PDF has no text.")

    chunks = chunk_text(text)
    preview = chunks[0] if chunks else ""

    # NEW (Step B): turn the chunks into numbers ONCE, and save them in the database.
    try:
        vectors = embed_documents(chunks)
    except Exception as error:
        print(f"[upload] Embedding failed: {type(error).__name__}: {error}")
        raise HTTPException(status_code=503, detail="The AI service is busy. Please try again in a moment.")

    document_id = save_document(file.filename, chunks, vectors)

    return {
        "document_id": document_id,
        "filename": file.filename,
        "characters": len(text),
        "num_chunks": len(chunks),
        "preview": preview,
    }
