"""
Entry point of the FastAPI backend.

LEARN: FastAPI turns normal Python functions into HTTP endpoints.
The decorator @app.get("/health") means: when someone sends a GET request
to /health, run this function and return its result as JSON.
"""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.answer import answer_question
from app.chunking import chunk_text
from app.config import settings
import psycopg

from app.database import (
    activate_business,
    create_business,
    get_business,
    init_db,
    list_demo_requests,
    list_documents,
    save_demo_request,
    save_document,
    search_chunks,
    use_trial,
)
from app.rate_limit import client_ip, demo_limiter, signup_limiter
from app.embeddings import embed_documents, embed_query
from app.pdf_reader import InvalidPDFError, extract_text_from_pdf
from app.security import hash_key, new_business_key, require_admin, require_business_admin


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


# ---------------------------------------------------------------------------
# Businesses (multi-tenancy): each shop has its own documents and chat.
# ---------------------------------------------------------------------------

# Free trial: a new shop can try Pearl a few times, then must contact us.
TRIAL_MESSAGES = 3
TRIAL_UPLOADS = 3

SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"
# LEARN: a simple email check (something@something.something). Real proof that
# the email works needs a confirmation email; we'll add that later.
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class NewBusiness(BaseModel):
    # LEARN: a "slug" is the short name used in web addresses: /chat/sunrise-bakery
    # The pattern only allows lowercase letters, numbers and dashes (safe in URLs).
    slug: str = Field(pattern=SLUG_PATTERN, min_length=3, max_length=40)
    name: str = Field(min_length=1, max_length=80)


class SignUp(NewBusiness):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=120)


def public_info(business: dict) -> dict:
    """What anyone may see about a shop. NEVER the key hash or the email."""
    trial = business.get("plan") == "trial"
    return {
        "slug": business["slug"],
        "name": business["name"],
        "plan": business.get("plan", "active"),
        "messages_left": max(0, TRIAL_MESSAGES - business.get("messages_used", 0)) if trial else None,
    }


@app.post("/signup", status_code=201)
def sign_up(new: SignUp, request: Request) -> dict:
    """
    PUBLIC: any shop owner can create a FREE TRIAL Pearl by themselves.
    Protected by a rate limit, and the trial has only a few free answers.
    """
    signup_limiter.check(client_ip(request))
    key = new_business_key()
    try:
        business = create_business(new.slug, new.name, hash_key(key), plan="trial", contact_email=new.email)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="This shop link is already taken. Please choose another one.")
    return {"slug": business["slug"], "name": business["name"], "admin_key": key}


@app.post("/businesses", status_code=201, dependencies=[Depends(require_admin)])
def add_business(new: NewBusiness) -> dict:
    """
    Only YOU (platform admin) create a business this way: no trial limits. The response contains the shop
    owner's key. It is shown ONLY ONCE: we store just its hash, so we can't show it again.
    """
    key = new_business_key()
    try:
        business = create_business(new.slug, new.name, hash_key(key))
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="A business with this slug already exists.")
    return {"slug": business["slug"], "name": business["name"], "admin_key": key}


@app.get("/businesses/{slug}")
def business_info(slug: str) -> dict:
    """Public info for the chat page header (never the key hash!)."""
    business = get_business(slug)
    if business is None:
        raise HTTPException(status_code=404, detail="Business not found.")
    return public_info(business)


@app.post("/businesses/{slug}/activate", dependencies=[Depends(require_admin)])
def activate(slug: str) -> dict:
    """Only YOU: after a shop owner pays, remove their trial limits."""
    if not activate_business(slug):
        raise HTTPException(status_code=404, detail="Business not found.")
    return {"slug": slug, "plan": "active"}


@app.post("/businesses/{slug}/documents")
async def upload_document(file: UploadFile, business: dict = Depends(require_business_admin)) -> dict:
    """Upload a PDF for ONE business: read its text, cut it into chunks, save them."""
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

    # Trial check AFTER the free checks above, and BEFORE the paid AI call below.
    if not use_trial(business["id"], "uploads_used", TRIAL_UPLOADS):
        raise HTTPException(status_code=402, detail="Your free trial uploads are finished. Book a demo to continue.")

    chunks = chunk_text(text)
    preview = chunks[0] if chunks else ""

    try:
        vectors = embed_documents(chunks)
    except Exception as error:
        print(f"[upload] Embedding failed: {type(error).__name__}: {error}")
        raise HTTPException(status_code=503, detail="The AI service is busy. Please try again in a moment.")

    document_id = save_document(business["id"], file.filename, chunks, vectors)

    return {
        "document_id": document_id,
        "filename": file.filename,
        "characters": len(text),
        "num_chunks": len(chunks),
        "preview": preview,
    }


@app.get("/businesses/{slug}/documents")
def get_documents(business: dict = Depends(require_business_admin)) -> list[dict]:
    """The admin page uses this to show what Pearl knows for this business."""
    return list_documents(business["id"])


# ---------------------------------------------------------------------------
# "Book a demo" form
# ---------------------------------------------------------------------------

class DemoRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(pattern=EMAIL_PATTERN, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    business_slug: str | None = Field(default=None, max_length=40)
    message: str | None = Field(default=None, max_length=1000)


@app.post("/demo-requests", status_code=201)
def book_demo(demo: DemoRequest, request: Request) -> dict:
    """PUBLIC: a shop owner asks you for a demo. Saved so you can contact them."""
    demo_limiter.check(client_ip(request))
    request_id = save_demo_request(demo.name, demo.email, demo.phone, demo.business_slug, demo.message)
    return {"id": request_id}


@app.get("/demo-requests", dependencies=[Depends(require_admin)])
def get_demo_requests() -> list[dict]:
    """Only YOU: read who wants a demo."""
    return list_demo_requests()


# ---------------------------------------------------------------------------
# The chat endpoint (public: customers need no key)
# ---------------------------------------------------------------------------

MIN_SCORE = 0.5  # chunks less similar than this are ignored (probably unrelated)


class ChatRequest(BaseModel):
    """
    LEARN: this describes what the website must SEND us.
    FastAPI checks it automatically: if the question is missing, empty,
    or longer than 500 characters, the request is rejected with a 422 error
    before our code even runs. (Security: no giant questions that cost us money!)
    """

    question: str = Field(min_length=1, max_length=500)


@app.post("/businesses/{slug}/chat")
def chat(slug: str, request: ChatRequest) -> dict:
    """A customer asks ONE business a question; we answer from THAT business's documents only."""
    business = get_business(slug)
    if business is None:
        raise HTTPException(status_code=404, detail="Business not found.")

    # 0. Free trial: is there a free answer left? (Checked BEFORE we pay for any AI call.)
    # LEARN: 402 = "Payment Required", the HTTP code made for exactly this.
    if not use_trial(business["id"], "messages_used", TRIAL_MESSAGES):
        raise HTTPException(status_code=402, detail="This Pearl's free trial is finished.")

    # 1. Question -> numbers
    try:
        question_vector = embed_query(request.question)
    except Exception:
        raise HTTPException(status_code=503, detail="The AI service is busy. Please try again in a moment.")

    # 2. Find the 3 closest chunks, in THIS business's documents only
    results = search_chunks(business["id"], question_vector, k=3)

    # 3. Keep only the good matches
    context = [content for content, score in results if score >= MIN_SCORE]

    # 4. Gemini writes the answer
    answer = answer_question(request.question, context)

    # 5. Send it back (+ how many free answers are left, so the page can show it)
    messages_left = None
    if business.get("plan") == "trial":
        messages_left = max(0, TRIAL_MESSAGES - business.get("messages_used", 0) - 1)
    return {"answer": answer, "sources": context, "messages_left": messages_left}
