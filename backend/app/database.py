"""
Database: businesses, their documents, and the chunks + embeddings of each document.

LEARN (basic English):
    Pearl is like an apartment building. Each BUSINESS is one apartment:
    it has its own documents, and its chat must only ever see ITS OWN chunks.
    This idea is called "multi-tenancy" (many tenants, one system).

Our tables:
    businesses: one row per shop          (id, slug, name, admin_key_hash, plan, usage counters...)
    documents:  one row per uploaded PDF  (id, business_id, filename, created_at)
    chunks:     one row per chunk         (id, document_id, chunk_index, content, embedding)

    menu_items: what each shop sells, with prices in SEN (RM 4.50 = 450)
    orders:      one row per customer order (total in SEN, status, name + phone)
    order_items: what is inside each order, with a COPY of the name and price
    opening_hours, closed_days: when each shop is open
    demo_requests: people who filled the "Book a demo" form (your future customers!)

A chunk belongs to a document, and a document belongs to a business.
So to know a chunk's business, we JOIN chunks -> documents.
"""

from datetime import date, datetime, time
from uuid import UUID

import psycopg
from pgvector.psycopg import register_vector

from app.config import settings
from app.embeddings import EMBEDDING_SIZE
from app.orders import MAX_QUANTITY, new_order_code, order_total


def get_connection() -> psycopg.Connection:
    """Open a connection to Postgres, using the address from .env."""
    connection = psycopg.connect(settings.database_url, autocommit=True)
    register_vector(connection)  # teaches psycopg how to send/receive vectors
    return connection


def init_db() -> None:
    """Create the vector extension and our tables (only if they don't exist yet)."""
    with psycopg.connect(settings.database_url, autocommit=True) as connection:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS businesses (
                id              SERIAL PRIMARY KEY,
                slug            TEXT NOT NULL UNIQUE,
                name            TEXT NOT NULL,
                admin_key_hash  TEXT NOT NULL,
                created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        # Free trial columns (a migration, like business_id below).
        # plan: 'trial' (free, limited) or 'active' (paying customer, no limits).
        # Shops made before this change, or by you, are 'active'.
        for column in (
            "plan TEXT NOT NULL DEFAULT 'active'",
            "messages_used INTEGER NOT NULL DEFAULT 0",
            "uploads_used INTEGER NOT NULL DEFAULT 0",
            "contact_email TEXT",
            "last_order_minutes INTEGER NOT NULL DEFAULT 30",  # last order = 30 min before closing
            "orders_paused BOOLEAN NOT NULL DEFAULT FALSE",    # the owner's Pause button
            # 'approve' = the owner accepts each order, 'auto' = accepted right away
            "order_mode TEXT NOT NULL DEFAULT 'approve' CHECK (order_mode IN ('approve', 'auto'))",
        ):
            connection.execute(f"ALTER TABLE businesses ADD COLUMN IF NOT EXISTS {column}")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS demo_requests (
                id             SERIAL PRIMARY KEY,
                name           TEXT NOT NULL,
                email          TEXT NOT NULL,
                phone          TEXT,
                business_slug  TEXT,
                message        TEXT,
                created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id          SERIAL PRIMARY KEY,
                business_id INTEGER REFERENCES businesses(id) ON DELETE CASCADE,
                filename    TEXT NOT NULL,
                created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        # LEARN: a database made BEFORE multi-tenancy has a documents table
        # without business_id. This adds the column to old databases too.
        # (Changing an existing table's shape is called a "migration".)
        connection.execute(
            "ALTER TABLE documents ADD COLUMN IF NOT EXISTS "
            "business_id INTEGER REFERENCES businesses(id) ON DELETE CASCADE"
        )
        # The document's full text, so Pearl can read the whole menu at once.
        connection.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS full_text TEXT")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS menu_items (
                id           SERIAL PRIMARY KEY,
                business_id  INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
                name         TEXT NOT NULL,
                category     TEXT NOT NULL DEFAULT '',
                description  TEXT NOT NULL DEFAULT '',
                price_sen    INTEGER NOT NULL CHECK (price_sen > 0),
                available    BOOLEAN NOT NULL DEFAULT TRUE,
                published    BOOLEAN NOT NULL DEFAULT FALSE,
                created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        # Personal data: only a name and a phone number (Malaysia's PDPA law).
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id              SERIAL PRIMARY KEY,
                business_id     INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
                status          TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN (
                                    'waiting', 'accepted', 'preparing', 'ready', 'done',
                                    'rejected', 'expired', 'cancelled')),
                customer_name   TEXT NOT NULL,
                customer_phone  TEXT NOT NULL,
                note            TEXT NOT NULL DEFAULT '',
                pickup_at       TIMESTAMPTZ NOT NULL,
                total_sen       INTEGER NOT NULL CHECK (total_sen > 0),
                created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        for column in (
            "code TEXT UNIQUE",           # the customer's tracking code
            "request_id UUID",            # made by the browser, once per order (stops double clicks)
            "expires_at TIMESTAMPTZ",     # a waiting order dies after this
            "status_reason TEXT NOT NULL DEFAULT ''",  # why the owner rejected or cancelled
        ):
            connection.execute(f"ALTER TABLE orders ADD COLUMN IF NOT EXISTS {column}")
        connection.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS orders_one_per_request ON orders (business_id, request_id)"
        )
        # LEARN: name and price_sen are a COPY, like a paper receipt. The menu can change
        # tomorrow, but this order must not. If the owner deletes the menu item,
        # menu_item_id becomes empty (SET NULL) and the copy stays.
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS order_items (
                id            SERIAL PRIMARY KEY,
                order_id      INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                menu_item_id  INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
                name          TEXT NOT NULL,
                price_sen     INTEGER NOT NULL CHECK (price_sen > 0),
                quantity      INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND {MAX_QUANTITY})
            )
            """
        )
        # PRIMARY KEY (business_id, weekday) = one row per shop per day, never two.
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS opening_hours (
                business_id  INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
                weekday      INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
                opens_at     TIME NOT NULL,
                closes_at    TIME NOT NULL,
                PRIMARY KEY (business_id, weekday)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS closed_days (
                business_id  INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
                day          DATE NOT NULL,
                reason       TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (business_id, day)
            )
            """
        )
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS chunks (
                id           SERIAL PRIMARY KEY,
                document_id  INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                chunk_index  INTEGER NOT NULL,
                content      TEXT NOT NULL,
                embedding    vector({EMBEDDING_SIZE}) NOT NULL
            )
            """
        )


# ---------------------------------------------------------------------------
# Businesses
# ---------------------------------------------------------------------------

def create_business(
    slug: str, name: str, admin_key_hash: str, plan: str = "active", contact_email: str | None = None
) -> dict:
    """Add a new business. Raises psycopg.errors.UniqueViolation if the slug is taken."""
    with get_connection() as connection:
        business_id = connection.execute(
            "INSERT INTO businesses (slug, name, admin_key_hash, plan, contact_email) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (slug, name, admin_key_hash, plan, contact_email),
        ).fetchone()[0]
    return {"id": business_id, "slug": slug, "name": name, "plan": plan}


def get_business(slug: str) -> dict | None:
    """Find a business by its slug (like "sunrise-bakery"). None if it doesn't exist."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, slug, name, admin_key_hash, plan, messages_used, uploads_used "
            "FROM businesses WHERE slug = %s",
            (slug,),
        ).fetchone()
    if row is None:
        return None
    business_id, slug, name, admin_key_hash, plan, messages_used, uploads_used = row
    return {
        "id": business_id,
        "slug": slug,
        "name": name,
        "admin_key_hash": admin_key_hash,
        "plan": plan,
        "messages_used": messages_used,
        "uploads_used": uploads_used,
    }


TRIAL_COUNTERS = ("messages_used", "uploads_used")  # the only columns use_trial may touch


def use_trial(business_id: int, counter: str, limit: int) -> bool:
    """
    Try to use ONE free message (or upload). Returns True if allowed, False if the trial is finished.
    'active' shops are always allowed (their counter still goes up, for statistics).

    LEARN: the check and the +1 happen in ONE SQL command. If we did "read the
    number, check it in Python, then save +1", two customers clicking at the SAME
    moment could both read 2 and both get the "last" free answer. That bug is
    called a "race condition". Doing it in one UPDATE makes it impossible.
    """
    if counter not in TRIAL_COUNTERS:  # never put unknown text into SQL
        raise ValueError(f"Unknown counter: {counter}")
    with get_connection() as connection:
        row = connection.execute(
            f"UPDATE businesses SET {counter} = {counter} + 1 "
            f"WHERE id = %s AND (plan = 'active' OR {counter} < %s) RETURNING id",
            (business_id, limit),
        ).fetchone()
    return row is not None


def activate_business(slug: str) -> bool:
    """Turn a trial shop into a paying ('active') shop. False if the slug doesn't exist."""
    with get_connection() as connection:
        row = connection.execute(
            "UPDATE businesses SET plan = 'active' WHERE slug = %s RETURNING id", (slug,)
        ).fetchone()
    return row is not None


# ---------------------------------------------------------------------------
# Demo requests (the "Book a demo" form)
# ---------------------------------------------------------------------------

def save_demo_request(
    name: str, email: str, phone: str | None, business_slug: str | None, message: str | None
) -> int:
    with get_connection() as connection:
        return connection.execute(
            "INSERT INTO demo_requests (name, email, phone, business_slug, message) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (name, email, phone, business_slug, message),
        ).fetchone()[0]


def list_demo_requests() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT id, name, email, phone, business_slug, message, created_at "
            "FROM demo_requests ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return [
        {
            "id": id_,
            "name": name,
            "email": email,
            "phone": phone,
            "business_slug": business_slug,
            "message": message,
            "created_at": created_at.isoformat(),
        }
        for id_, name, email, phone, business_slug, message, created_at in rows
    ]


def list_businesses() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute("SELECT id, slug, name FROM businesses ORDER BY id").fetchall()
    return [{"id": id_, "slug": slug, "name": name} for id_, slug, name in rows]


# ---------------------------------------------------------------------------
# Documents and chunks (always for ONE business)
# ---------------------------------------------------------------------------

def save_document(
    business_id: int, filename: str, chunks: list[str], vectors: list[list[float]], full_text: str | None = None
) -> int:
    """Save one document and all its chunks + vectors. Returns the new document id."""
    if len(chunks) != len(vectors):
        raise ValueError("Each chunk needs exactly one vector.")

    with get_connection() as connection:
        # LEARN: a "transaction" = all or nothing. If saving chunk 5 fails,
        # the document and chunks 1-4 are cancelled too. No half-saved documents.
        with connection.transaction():
            # Same filename uploaded again BY THE SAME BUSINESS = a new version.
            # Delete the old one first (its chunks go too, thanks to ON DELETE CASCADE).
            # Another business with a file of the same name is NOT touched.
            connection.execute(
                "DELETE FROM documents WHERE business_id = %s AND filename = %s",
                (business_id, filename),
            )

            document_id = connection.execute(
                "INSERT INTO documents (business_id, filename, full_text) VALUES (%s, %s, %s) RETURNING id",
                (business_id, filename, full_text),
            ).fetchone()[0]

            for index, (content, vector) in enumerate(zip(chunks, vectors)):
                # LEARN (security!): we NEVER put values inside the SQL text ourselves.
                # The %s placeholders let psycopg send values separately,
                # which blocks "SQL injection" attacks.
                connection.execute(
                    "INSERT INTO chunks (document_id, chunk_index, content, embedding) "
                    "VALUES (%s, %s, %s, %s)",
                    (document_id, index, content, vector),
                )
    return document_id


def search_chunks(business_id: int, query_vector: list[float], k: int = 3) -> list[tuple[str, float]]:
    """
    Find the k chunks closest in meaning to the question, ONLY in this business's documents.
    Returns [(chunk_text, score), ...], best first. Score: 1 = same meaning, 0 = unrelated.

    LEARN: the "WHERE d.business_id = %s" line is the wall between apartments.
    Without it, the bakery's bot could answer with the restaurant's menu.
    `<=>` is pgvector's "cosine distance": distance = 1 - similarity.
    """
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT c.content, 1 - (c.embedding <=> %s::vector) AS score
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE d.business_id = %s
            ORDER BY c.embedding <=> %s::vector
            LIMIT %s
            """,
            (query_vector, business_id, query_vector, k),
        ).fetchall()
    return [(content, float(score)) for content, score in rows]


def list_documents(business_id: int) -> list[dict]:
    """This business's documents, newest first, with how many chunks each has."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT d.id, d.filename, d.created_at, COUNT(c.id) AS num_chunks
            FROM documents d
            LEFT JOIN chunks c ON c.document_id = d.id
            WHERE d.business_id = %s
            GROUP BY d.id
            ORDER BY d.created_at DESC, d.id DESC
            """,
            (business_id,),
        ).fetchall()
    return [
        {"id": id_, "filename": filename, "created_at": created_at.isoformat(), "num_chunks": num_chunks}
        for id_, filename, created_at, num_chunks in rows
    ]


def get_documents_text(business_id: int) -> str:
    """All of this business's documents as one text (for reading the menu)."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT d.filename,
                   COALESCE(d.full_text, string_agg(c.content, E'\n' ORDER BY c.chunk_index)) AS text
            FROM documents d
            LEFT JOIN chunks c ON c.document_id = d.id
            WHERE d.business_id = %s
            GROUP BY d.id
            ORDER BY d.id
            """,
            (business_id,),
        ).fetchall()
    # (Old documents have no full_text, so we glue their chunks back together.)
    return "\n\n".join(f"--- {filename} ---\n{text or ''}" for filename, text in rows)


# ---------------------------------------------------------------------------
# Menu items (always for ONE business: every query has "business_id = %s")
# ---------------------------------------------------------------------------

MENU_COLUMNS = "id, name, category, description, price_sen, available, published"
MENU_EDITABLE = ("name", "category", "description", "price_sen", "available")  # never business_id!


def _menu_row(row) -> dict:
    id_, name, category, description, price_sen, available, published = row
    return {
        "id": id_,
        "name": name,
        "category": category,
        "description": description,
        "price_sen": price_sen,
        "available": available,
        "published": published,
    }


def list_menu(business_id: int, public_only: bool = False) -> list[dict]:
    """The owner sees everything; customers (public_only) see only published + available items."""
    extra = "AND published AND available" if public_only else ""
    with get_connection() as connection:
        rows = connection.execute(
            f"SELECT {MENU_COLUMNS} FROM menu_items WHERE business_id = %s {extra} ORDER BY category, id",
            (business_id,),
        ).fetchall()
    return [_menu_row(row) for row in rows]


def replace_draft_menu(business_id: int, items: list[dict]) -> int:
    """Pearl's new suggestions replace the OLD drafts. Published items are never touched."""
    with get_connection() as connection:
        with connection.transaction():
            connection.execute("DELETE FROM menu_items WHERE business_id = %s AND NOT published", (business_id,))
            for item in items:
                connection.execute(
                    "INSERT INTO menu_items (business_id, name, category, description, price_sen, published) "
                    "VALUES (%s, %s, %s, %s, %s, FALSE)",
                    (business_id, item["name"], item["category"], item["description"], item["price_sen"]),
                )
    return len(items)


def add_menu_item(business_id: int, name: str, category: str, description: str, price_sen: int, available: bool) -> dict:
    """The owner adds an item by hand. It's live right away (the owner IS the human check)."""
    with get_connection() as connection:
        row = connection.execute(
            "INSERT INTO menu_items (business_id, name, category, description, price_sen, available, published) "
            f"VALUES (%s, %s, %s, %s, %s, %s, TRUE) RETURNING {MENU_COLUMNS}",
            (business_id, name, category, description, price_sen, available),
        ).fetchone()
    return _menu_row(row)


def update_menu_item(business_id: int, item_id: int, changes: dict) -> dict | None:
    """
    Change some fields of ONE item. None if the item doesn't exist IN THIS SHOP.
    LEARN: "WHERE id = %s AND business_id = %s" stops the bakery owner from editing
    item 5 of ANOTHER shop just by changing the number in the request. Skipping that
    check is a famous bug called IDOR (Insecure Direct Object Reference).
    """
    changes = {key: value for key, value in changes.items() if key in MENU_EDITABLE}
    if not changes:
        rows = [item for item in list_menu(business_id) if item["id"] == item_id]
        return rows[0] if rows else None
    assignments = ", ".join(f"{column} = %s" for column in changes)  # column names come from our whitelist
    with get_connection() as connection:
        row = connection.execute(
            f"UPDATE menu_items SET {assignments} WHERE id = %s AND business_id = %s RETURNING {MENU_COLUMNS}",
            (*changes.values(), item_id, business_id),
        ).fetchone()
    return _menu_row(row) if row else None


def delete_menu_item(business_id: int, item_id: int) -> bool:
    with get_connection() as connection:
        row = connection.execute(
            "DELETE FROM menu_items WHERE id = %s AND business_id = %s RETURNING id", (item_id, business_id)
        ).fetchone()
    return row is not None


def publish_menu(business_id: int) -> int:
    """The owner checked the drafts: make them live. Returns how many were published."""
    with get_connection() as connection:
        rows = connection.execute(
            "UPDATE menu_items SET published = TRUE WHERE business_id = %s AND NOT published RETURNING id",
            (business_id,),
        ).fetchall()
    return len(rows)


# ---------------------------------------------------------------------------
# Orders (always for ONE business)
# ---------------------------------------------------------------------------

ORDER_MINUTES = 15  # the owner has 15 minutes to answer


def get_order_by_request(business_id: int, request_id: UUID) -> dict | None:
    """The order this request already made, or None."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, code, status, total_sen FROM orders WHERE business_id = %s AND request_id = %s",
            (business_id, request_id),
        ).fetchone()
    return dict(zip(("id", "code", "status", "total_sen"), row)) if row else None


def count_waiting_orders(business_id: int, customer_phone: str) -> int:
    with get_connection() as connection:
        return connection.execute(
            "SELECT COUNT(*) FROM orders WHERE business_id = %s AND customer_phone = %s "
            "AND status = 'waiting' AND expires_at > now()",
            (business_id, customer_phone),
        ).fetchone()[0]


def save_order(
    business_id: int,
    lines: list[dict],
    customer_name: str,
    customer_phone: str,
    pickup_at: datetime,
    note: str = "",
    request_id: UUID | None = None,
    status: str = "waiting",
) -> dict:
    """
    Save one order and its items. `lines` must come from price_lines() in app/orders.py,
    so the names and prices are OURS. The total is calculated here, never received.
    LEARN: a double click sends the same request_id twice. The UNIQUE index lets only the
    first one in (ON CONFLICT DO NOTHING), and the second one gets the first order back.
    """
    total_sen = order_total(lines)
    with get_connection() as connection:
        # All or nothing: if one item fails, the order is cancelled too (like save_document).
        with connection.transaction():
            row = connection.execute(
                "INSERT INTO orders (business_id, customer_name, customer_phone, pickup_at, note, total_sen, "
                "code, request_id, status, expires_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, now() + make_interval(mins => %s)) "
                "ON CONFLICT (business_id, request_id) DO NOTHING RETURNING id, code, status",
                (business_id, customer_name, customer_phone, pickup_at, note, total_sen,
                 new_order_code(), request_id, status, ORDER_MINUTES),
            ).fetchone()
            if row is None:
                return get_order_by_request(business_id, request_id)
            order_id, code, status = row
            for line in lines:
                connection.execute(
                    "INSERT INTO order_items (order_id, menu_item_id, name, price_sen, quantity) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (order_id, line["menu_item_id"], line["name"], line["price_sen"], line["quantity"]),
                )
    return {"id": order_id, "code": code, "status": status, "total_sen": total_sen}


def expire_old_orders(business_id: int) -> None:
    """Waiting orders that nobody answered in time become 'expired'. We call it before we read orders."""
    with get_connection() as connection:
        connection.execute(
            "UPDATE orders SET status = 'expired', updated_at = now() "
            "WHERE business_id = %s AND status = 'waiting' AND expires_at <= now()",
            (business_id,),
        )


ORDER_COLUMNS = (
    "id", "code", "status", "status_reason", "customer_name", "customer_phone",
    "note", "pickup_at", "total_sen", "created_at", "expires_at",
)


def list_orders(business_id: int, order_id: int | None = None) -> list[dict]:
    """This shop's newest 100 orders with their items (or only one order, if you give its id)."""
    expire_old_orders(business_id)
    only_one = "AND id = %s" if order_id is not None else ""
    values = (business_id, order_id) if order_id is not None else (business_id,)
    with get_connection() as connection:
        rows = connection.execute(
            f"SELECT {', '.join(ORDER_COLUMNS)} FROM orders WHERE business_id = %s {only_one} "
            "ORDER BY created_at DESC, id DESC LIMIT 100",
            values,
        ).fetchall()
        orders = [{**dict(zip(ORDER_COLUMNS, row)), "items": []} for row in rows]
        by_id = {order["id"]: order for order in orders}
        # One query for the items of ALL these orders (not one query per order, which is slow).
        items = connection.execute(
            "SELECT order_id, name, price_sen, quantity FROM order_items WHERE order_id = ANY(%s) ORDER BY id",
            (list(by_id),),
        ).fetchall()
    for item_order_id, name, price_sen, quantity in items:
        by_id[item_order_id]["items"].append({"name": name, "price_sen": price_sen, "quantity": quantity})
    return orders


def find_order(code: str) -> dict | None:
    """
    Which order (and which shop) has this tracking code? None if nobody has it.
    This is the only order query without a business_id: the customer has only the code.
    """
    with get_connection() as connection:
        row = connection.execute(
            "SELECT o.id, o.business_id, b.slug, b.name FROM orders o "
            "JOIN businesses b ON b.id = o.business_id WHERE o.code = %s",
            (code,),
        ).fetchone()
    return dict(zip(("id", "business_id", "shop_slug", "shop_name"), row)) if row else None


def move_order(business_id: int, order_id: int, new_status: str, allowed_from: list[str], reason: str = "") -> bool:
    """
    Change the status, only if the order is in one of the `allowed_from` statuses. False if not.

    LEARN: the check and the change are ONE command (like use_trial). If Accept and Reject
    arrive at the same moment, the second one sees the new status, and changes nothing.
    """
    with get_connection() as connection:
        row = connection.execute(
            "UPDATE orders SET status = %s, status_reason = %s, updated_at = now() "
            "WHERE id = %s AND business_id = %s AND status = ANY(%s) "
            "AND (status <> 'waiting' OR expires_at > now()) RETURNING id",
            (new_status, reason, order_id, business_id, allowed_from),
        ).fetchone()
    return row is not None


# ---------------------------------------------------------------------------
# Opening hours (always for ONE business). The open/closed rule is in app/hours.py.
# ---------------------------------------------------------------------------

def set_opening_hours(business_id: int, hours: dict[int, tuple[time, time]]) -> None:
    """Replace the whole week. A day that is not in `hours` = closed."""
    with get_connection() as connection:
        with connection.transaction():
            connection.execute("DELETE FROM opening_hours WHERE business_id = %s", (business_id,))
            for weekday, (opens_at, closes_at) in hours.items():
                connection.execute(
                    "INSERT INTO opening_hours (business_id, weekday, opens_at, closes_at) VALUES (%s, %s, %s, %s)",
                    (business_id, weekday, opens_at, closes_at),
                )


def set_closed_days(business_id: int, closed_days: dict[date, str]) -> None:
    """Replace all special closed days: {day: reason}."""
    with get_connection() as connection:
        with connection.transaction():
            connection.execute("DELETE FROM closed_days WHERE business_id = %s", (business_id,))
            for day, reason in closed_days.items():
                connection.execute(
                    "INSERT INTO closed_days (business_id, day, reason) VALUES (%s, %s, %s)",
                    (business_id, day, reason),
                )


ORDER_SETTINGS = ("last_order_minutes", "orders_paused", "order_mode")  # the only columns the owner may change here


def update_order_settings(business_id: int, changes: dict) -> None:
    changes = {column: value for column, value in changes.items() if column in ORDER_SETTINGS}
    if not changes:
        return
    assignments = ", ".join(f"{column} = %s" for column in changes)  # column names come from our whitelist
    with get_connection() as connection:
        connection.execute(f"UPDATE businesses SET {assignments} WHERE id = %s", (*changes.values(), business_id))


def get_hours(business_id: int) -> dict:
    """Everything we need to know if this shop takes orders now."""
    with get_connection() as connection:
        order_settings = connection.execute(
            f"SELECT {', '.join(ORDER_SETTINGS)} FROM businesses WHERE id = %s", (business_id,)
        ).fetchone()
        hours = connection.execute(
            "SELECT weekday, opens_at, closes_at FROM opening_hours WHERE business_id = %s ORDER BY weekday",
            (business_id,),
        ).fetchall()
        closed_days = connection.execute(
            "SELECT day, reason FROM closed_days WHERE business_id = %s ORDER BY day", (business_id,)
        ).fetchall()
    return {
        "hours": {weekday: (opens_at, closes_at) for weekday, opens_at, closes_at in hours},
        "closed_days": dict(closed_days),
        **dict(zip(ORDER_SETTINGS, order_settings)),
    }


def count_chunks(business_id: int | None = None) -> int:
    """Chunks of one business, or of everyone if business_id is None."""
    with get_connection() as connection:
        if business_id is None:
            return connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        return connection.execute(
            "SELECT COUNT(*) FROM chunks c JOIN documents d ON d.id = c.document_id WHERE d.business_id = %s",
            (business_id,),
        ).fetchone()[0]


def clear_all() -> None:
    """Delete everything. Used by tests and the reset script."""
    with get_connection() as connection:
        connection.execute(
            "TRUNCATE order_items, orders, opening_hours, closed_days, chunks, documents, menu_items, "
            "businesses, demo_requests RESTART IDENTITY"
        )
