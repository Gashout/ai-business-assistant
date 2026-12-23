"""
Entry point of the FastAPI backend.

LEARN: FastAPI turns normal Python functions into HTTP endpoints.
The decorator @app.get("/health") means: when someone sends a GET request
to /health, run this function and return its result as JSON.
"""

from contextlib import asynccontextmanager
from datetime import date, time, timedelta
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.answer import answer_question
from app.chunking import chunk_text
from app.config import settings
import psycopg

from app.database import (
    activate_business,
    add_menu_item,
    count_waiting_orders,
    create_business,
    delete_menu_item,
    find_order,
    get_business,
    get_documents_text,
    get_hours,
    get_order_by_request,
    init_db,
    list_demo_requests,
    list_documents,
    list_menu,
    list_orders,
    move_order,
    publish_menu,
    replace_draft_menu,
    save_demo_request,
    save_document,
    save_order,
    search_chunks,
    set_closed_days,
    set_opening_hours,
    update_menu_item,
    update_order_settings,
    use_trial,
)
from app.hours import closing_time, is_open, malaysia_now
from app.menu import MAX_PRICE_SEN, MenuReadError, extract_menu
from app.orders import (
    CUSTOMER_CAN_CANCEL,
    MAX_LINES,
    MAX_QUANTITY,
    MAX_WAITING_PER_PHONE,
    OWNER_MOVES,
    OrderError,
    clean_phone,
    order_total,
    price_lines,
)
from app.rate_limit import client_ip, demo_limiter, menu_read_limiter, order_limiter, signup_limiter, wrong_code_limiter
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
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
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

    document_id = save_document(business["id"], file.filename, chunks, vectors, full_text=text)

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
# Menu: Pearl suggests it from the documents (drafts), the owner checks and publishes.
# ---------------------------------------------------------------------------

class MenuItemIn(BaseModel):
    """
    LEARN: the API takes prices in SEN (whole numbers), never decimals.
    gt=0 and le=MAX_PRICE_SEN: FastAPI refuses RM 0 or RM 1,000,000 by itself.
    """

    name: str = Field(min_length=1, max_length=80)
    category: str = Field(default="", max_length=40)
    description: str = Field(default="", max_length=200)
    price_sen: int = Field(gt=0, le=MAX_PRICE_SEN)
    available: bool = True


class MenuItemChanges(BaseModel):
    """Every field is optional: send only what changed (e.g. {"available": false} = sold out)."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    category: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=200)
    price_sen: int | None = Field(default=None, gt=0, le=MAX_PRICE_SEN)
    available: bool | None = None


@app.get("/businesses/{slug}/menu")
def get_menu(business: dict = Depends(require_business_admin)) -> list[dict]:
    """The OWNER's view: every item, drafts too."""
    return list_menu(business["id"])


@app.get("/businesses/{slug}/menu/public")
def get_public_menu(slug: str) -> list[dict]:
    """The CUSTOMER's view: only published items that are not sold out."""
    business = get_business(slug)
    if business is None:
        raise HTTPException(status_code=404, detail="Business not found.")
    return [
        {key: item[key] for key in ("id", "name", "category", "description", "price_sen")}
        for item in list_menu(business["id"], public_only=True)
    ]


@app.post("/businesses/{slug}/menu/read")
def read_menu_from_documents(business: dict = Depends(require_business_admin)) -> dict:
    """Pearl reads the shop's PDFs and suggests menu items. They are saved as DRAFTS."""
    menu_read_limiter.check(business["slug"])  # each read is a paid AI call
    text = get_documents_text(business["id"])
    if not text.strip():
        raise HTTPException(status_code=422, detail="Upload a PDF with your menu first.")
    try:
        items = extract_menu(text)
    except MenuReadError:
        raise HTTPException(status_code=503, detail="Pearl couldn't read your menu right now. Please try again in a moment.")
    found = replace_draft_menu(business["id"], items)
    return {"drafts": found}


@app.post("/businesses/{slug}/menu", status_code=201)
def add_item(item: MenuItemIn, business: dict = Depends(require_business_admin)) -> dict:
    return add_menu_item(business["id"], item.name, item.category, item.description, item.price_sen, item.available)


@app.patch("/businesses/{slug}/menu/{item_id}")
def change_item(item_id: int, changes: MenuItemChanges, business: dict = Depends(require_business_admin)) -> dict:
    # exclude_unset: only the fields the owner actually sent
    updated = update_menu_item(business["id"], item_id, changes.model_dump(exclude_unset=True, exclude_none=True))
    if updated is None:
        raise HTTPException(status_code=404, detail="Menu item not found.")
    return updated


@app.delete("/businesses/{slug}/menu/{item_id}", status_code=204)
def remove_item(item_id: int, business: dict = Depends(require_business_admin)) -> None:
    if not delete_menu_item(business["id"], item_id):
        raise HTTPException(status_code=404, detail="Menu item not found.")


@app.post("/businesses/{slug}/menu/publish")
def publish(business: dict = Depends(require_business_admin)) -> dict:
    """The owner checked the drafts: make them live for customers."""
    return {"published": publish_menu(business["id"])}


# ---------------------------------------------------------------------------
# Orders: ONE door. The order form and the chat both send orders here.
# ---------------------------------------------------------------------------

class OrderLineIn(BaseModel):
    """Only WHAT and HOW MANY. There is no price here: if someone sends one, it's ignored."""

    menu_item_id: int
    quantity: int = Field(ge=1, le=MAX_QUANTITY)


class OrderIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # "   " is not a name

    request_id: UUID  # the browser makes it once per order, so a double click = the same order
    items: list[OrderLineIn] = Field(min_length=1, max_length=MAX_LINES)
    customer_name: str = Field(min_length=1, max_length=80)
    customer_phone: str = Field(max_length=30)
    note: str = Field(default="", max_length=200)
    pickup_at: AwareDatetime  # must say its timezone
    expected_total_sen: int  # the total the customer SAW. Only used to compare.


@app.post("/businesses/{slug}/orders", status_code=201)
def place_order(slug: str, new: OrderIn, request: Request) -> dict:
    """PUBLIC: a customer places an order. The server checks everything again."""
    business = get_business(slug)
    if business is None:
        raise HTTPException(status_code=404, detail="Business not found.")

    # 1. A double click? Give back the order we already have.
    order = get_order_by_request(business["id"], new.request_id)
    if order is None:
        # 2. Is the shop taking orders now?
        shop, now = get_hours(business["id"]), malaysia_now()
        if shop["orders_paused"]:
            raise HTTPException(status_code=409, detail="Sorry, this shop is not taking orders right now.")
        if not is_open(shop["hours"], shop["closed_days"], now, shop["last_order_minutes"]):
            raise HTTPException(status_code=409, detail="Sorry, we're closed for orders now.")

        # 3. Pickup: from now until closing. (10 minutes of grace for slow typing.)
        closes_at = closing_time(shop["hours"], shop["closed_days"], now)
        if not now - timedelta(minutes=10) <= new.pickup_at <= closes_at:
            raise HTTPException(status_code=422, detail="Please choose a pickup time today, before we close.")

        # 4. OUR prices, from the public menu.
        try:
            phone = clean_phone(new.customer_phone)
            lines = price_lines(
                list_menu(business["id"], public_only=True), [line.model_dump() for line in new.items]
            )
        except OrderError as error:
            raise HTTPException(status_code=422, detail=str(error))

        # 5. Did the price change while the customer was choosing? Never charge a surprise.
        total = order_total(lines)
        if total != new.expected_total_sen:
            new_total = f"RM {total // 100}.{total % 100:02d}"
            raise HTTPException(
                status_code=409, detail=f"The price has changed. The new total is {new_total}. Please check and confirm again."
            )

        # 6. Stop spam.
        if count_waiting_orders(business["id"], phone) >= MAX_WAITING_PER_PHONE:
            raise HTTPException(status_code=429, detail="You already have orders waiting. Please wait for the shop to answer.")
        order_limiter.check(f"{slug}:{client_ip(request)}")

        # 7. Save.
        order = save_order(
            business["id"], lines, new.customer_name, phone, new.pickup_at, new.note, new.request_id,
            status="accepted" if shop["order_mode"] == "auto" else "waiting",
        )
    return {"code": order["code"], "status": order["status"], "total_sen": order["total_sen"]}


class DayHours(BaseModel):
    weekday: int = Field(ge=0, le=6)  # Monday = 0
    opens_at: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")  # "08:00"
    closes_at: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")


class ClosedDay(BaseModel):
    day: date
    reason: str = Field(default="", max_length=80)


class SettingsChanges(BaseModel):
    """Every field is optional: Pause sends only {"orders_paused": true}."""

    hours: list[DayHours] | None = None  # the whole week. A missing day = closed.
    closed_days: list[ClosedDay] | None = Field(default=None, max_length=100)
    last_order_minutes: int | None = Field(default=None, ge=0, le=240)
    orders_paused: bool | None = None
    order_mode: Literal["approve", "auto"] | None = None

    @field_validator("hours")
    @classmethod
    def each_day_once(cls, hours):
        if hours and len({day.weekday for day in hours}) != len(hours):
            raise ValueError("Each day can be in the list only once.")
        return hours


@app.get("/businesses/{slug}/settings")
def get_settings(business: dict = Depends(require_business_admin)) -> dict:
    """The owner's order settings, and if the shop takes orders at this moment."""
    shop = get_hours(business["id"])
    is_open_now = is_open(shop["hours"], shop["closed_days"], malaysia_now(), shop["last_order_minutes"])
    return {
        "hours": [
            {"weekday": weekday, "opens_at": f"{opens_at:%H:%M}", "closes_at": f"{closes_at:%H:%M}"}
            for weekday, (opens_at, closes_at) in shop["hours"].items()
        ],
        "closed_days": [{"day": day.isoformat(), "reason": reason} for day, reason in shop["closed_days"].items()],
        "last_order_minutes": shop["last_order_minutes"],
        "orders_paused": shop["orders_paused"],
        "order_mode": shop["order_mode"],
        "taking_orders": is_open_now and not shop["orders_paused"],
    }


@app.patch("/businesses/{slug}/settings")
def change_settings(changes: SettingsChanges, business: dict = Depends(require_business_admin)) -> dict:
    if changes.hours is not None:
        set_opening_hours(
            business["id"],
            {day.weekday: (time.fromisoformat(day.opens_at), time.fromisoformat(day.closes_at)) for day in changes.hours},
        )
    if changes.closed_days is not None:
        set_closed_days(business["id"], {closed.day: closed.reason for closed in changes.closed_days})
    update_order_settings(business["id"], changes.model_dump(exclude_none=True))
    return get_settings(business)


class OrderMove(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # LEARN: Literal = only these words. "expired" is not here: only our server can expire an order.
    status: Literal["accepted", "rejected", "preparing", "ready", "done", "cancelled"]
    reason: str = Field(default="", max_length=200)


@app.get("/businesses/{slug}/orders")
def get_orders(business: dict = Depends(require_business_admin)) -> list[dict]:
    """Only the OWNER: names and phone numbers are personal data."""
    return list_orders(business["id"])


@app.patch("/businesses/{slug}/orders/{order_id}")
def change_order(order_id: int, move: OrderMove, business: dict = Depends(require_business_admin)) -> dict:
    """The owner accepts, rejects, or moves an order to the next step."""
    if move.status == "cancelled" and not move.reason:
        raise HTTPException(status_code=422, detail="Please tell the customer why you cancel.")
    moved = move_order(business["id"], order_id, move.status, OWNER_MOVES[move.status], move.reason)
    found = list_orders(business["id"], order_id)
    if not found:
        raise HTTPException(status_code=404, detail="Order not found.")
    if not moved:
        raise HTTPException(status_code=409, detail=f"You can't do this: the order is now {found[0]['status']}.")
    return found[0]


# ---------------------------------------------------------------------------
# Tracking page: the customer has no login, only the order code.
# ---------------------------------------------------------------------------

# What anyone with the code may see. NEVER the name, the phone number or the note.
TRACKING_FIELDS = ("code", "status", "status_reason", "pickup_at", "total_sen", "expires_at", "items")


def find_order_or_404(code: str, request: Request) -> dict:
    """
    LEARN: we count only WRONG codes. A bot that tries many codes gets blocked,
    but a real customer can refresh the page as often as they want.
    """
    ip = client_ip(request)
    wrong_code_limiter.refuse_if_full(ip)
    order = find_order(code.strip().upper())
    if order is None:
        wrong_code_limiter.check(ip)
        raise HTTPException(status_code=404, detail="Order not found.")
    return order


def tracking_info(found: dict) -> dict:
    [order] = list_orders(found["business_id"], found["id"])
    return {
        "shop_name": found["shop_name"],
        "shop_slug": found["shop_slug"],
        "can_cancel": order["status"] in CUSTOMER_CAN_CANCEL,
        **{field: order[field] for field in TRACKING_FIELDS},
    }


@app.get("/orders/{code}")
def track_order(code: str, request: Request) -> dict:
    """PUBLIC: the customer follows their order."""
    return tracking_info(find_order_or_404(code, request))


@app.post("/orders/{code}/cancel")
def cancel_order(code: str, request: Request) -> dict:
    """PUBLIC: the customer cancels, but only before the shop starts cooking."""
    found = find_order_or_404(code, request)
    if not move_order(found["business_id"], found["id"], "cancelled", CUSTOMER_CAN_CANCEL):
        raise HTTPException(status_code=409, detail="This order can't be cancelled anymore. Please contact the shop.")
    return tracking_info(found)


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
