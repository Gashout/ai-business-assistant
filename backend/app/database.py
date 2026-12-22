"""
Database: businesses, their documents, and the chunks + embeddings of each document.

LEARN (basic English):
    Pearl is like an apartment building. Each BUSINESS is one apartment:
    it has its own documents, and its chat must only ever see ITS OWN chunks.
    This idea is called "multi-tenancy" (many tenants, one system).

Three tables:
    businesses: one row per shop          (id, slug, name, admin_key_hash, created_at)
    documents:  one row per uploaded PDF  (id, business_id, filename, created_at)
    chunks:     one row per chunk         (id, document_id, chunk_index, content, embedding)

A chunk belongs to a document, and a document belongs to a business.
So to know a chunk's business, we JOIN chunks -> documents.
"""

import psycopg
from pgvector.psycopg import register_vector

from app.config import settings
from app.embeddings import EMBEDDING_SIZE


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

def create_business(slug: str, name: str, admin_key_hash: str) -> dict:
    """Add a new business. Raises psycopg.errors.UniqueViolation if the slug is taken."""
    with get_connection() as connection:
        business_id = connection.execute(
            "INSERT INTO businesses (slug, name, admin_key_hash) VALUES (%s, %s, %s) RETURNING id",
            (slug, name, admin_key_hash),
        ).fetchone()[0]
    return {"id": business_id, "slug": slug, "name": name}


def get_business(slug: str) -> dict | None:
    """Find a business by its slug (like "sunrise-bakery"). None if it doesn't exist."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, slug, name, admin_key_hash FROM businesses WHERE slug = %s",
            (slug,),
        ).fetchone()
    if row is None:
        return None
    business_id, slug, name, admin_key_hash = row
    return {"id": business_id, "slug": slug, "name": name, "admin_key_hash": admin_key_hash}


def list_businesses() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute("SELECT id, slug, name FROM businesses ORDER BY id").fetchall()
    return [{"id": id_, "slug": slug, "name": name} for id_, slug, name in rows]


# ---------------------------------------------------------------------------
# Documents and chunks (always for ONE business)
# ---------------------------------------------------------------------------

def save_document(business_id: int, filename: str, chunks: list[str], vectors: list[list[float]]) -> int:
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
                "INSERT INTO documents (business_id, filename) VALUES (%s, %s) RETURNING id",
                (business_id, filename),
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
        connection.execute("TRUNCATE chunks, documents, businesses RESTART IDENTITY")
