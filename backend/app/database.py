"""
Database: save chunks and their embeddings, then search them by meaning.

LEARN (basic English):
    Before: every question re-read the PDF and re-embedded ALL chunks. Slow + costs money.
    Now:    embed ONCE when the PDF is uploaded, SAVE the numbers in Postgres,
            and for each question only embed the QUESTION, then let the database
            find the closest chunks. Fast + cheap. ⚡

    pgvector = a Postgres extension that can store vectors (lists of numbers)
    and find the most similar ones very fast.

Two tables:
    documents:  one row per uploaded PDF   (id, filename, created_at)
    chunks:     one row per chunk          (id, document_id, chunk_index, content, embedding)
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
            CREATE TABLE IF NOT EXISTS documents (
                id          SERIAL PRIMARY KEY,
                filename    TEXT NOT NULL,
                created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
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


def save_document(filename: str, chunks: list[str], vectors: list[list[float]]) -> int:
    """Save one document and all its chunks + vectors. Returns the new document id."""
    if len(chunks) != len(vectors):
        raise ValueError("Each chunk needs exactly one vector.")

    with get_connection() as connection:
        # LEARN: a "transaction" = all or nothing. If saving chunk 5 fails,
        # the document and chunks 1-4 are cancelled too. No half-saved documents.
        with connection.transaction():
            # Same filename uploaded again = a NEW VERSION of that document.
            # Delete the old one first (its chunks go too, thanks to ON DELETE CASCADE),
            # so customers never get answers from an old menu.
            connection.execute("DELETE FROM documents WHERE filename = %s", (filename,))

            document_id = connection.execute(
                "INSERT INTO documents (filename) VALUES (%s) RETURNING id",
                (filename,),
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


def search_chunks(query_vector: list[float], k: int = 3) -> list[tuple[str, float]]:
    """
    Find the k chunks closest in meaning to the question.
    Returns [(chunk_text, score), ...], best first. Score: 1 = same meaning, 0 = unrelated.

    LEARN: `<=>` is pgvector's "cosine distance" operator.
    distance = 1 - similarity, so we turn it back into a similarity score.
    """
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT content, 1 - (embedding <=> %s::vector) AS score
            FROM chunks
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (query_vector, query_vector, k),
        ).fetchall()
    return [(content, float(score)) for content, score in rows]


def list_documents() -> list[dict]:
    """All uploaded documents, newest first, with how many chunks each has."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT d.id, d.filename, d.created_at, COUNT(c.id) AS num_chunks
            FROM documents d
            LEFT JOIN chunks c ON c.document_id = d.id
            GROUP BY d.id
            ORDER BY d.created_at DESC, d.id DESC
            """
        ).fetchall()
    return [
        {"id": id_, "filename": filename, "created_at": created_at.isoformat(), "num_chunks": num_chunks}
        for id_, filename, created_at, num_chunks in rows
    ]


def count_chunks() -> int:
    with get_connection() as connection:
        return connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]


def clear_all() -> None:
    """Delete everything. Used by tests to start from a clean database."""
    with get_connection() as connection:
        connection.execute("TRUNCATE chunks, documents RESTART IDENTITY")
