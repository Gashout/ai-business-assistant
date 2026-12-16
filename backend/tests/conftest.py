"""
Shared test setup (pytest loads this file automatically).

LEARN: tests that touch the database use a SEPARATE database called
"assistant_test", so running tests never deletes your real data.
If the database isn't running (Docker stopped), those tests are SKIPPED, not failed.
"""

import psycopg
import pytest

from app.config import settings


def _test_database_url() -> str:
    base, _, _name = settings.database_url.rpartition("/")
    return f"{base}/assistant_test"


@pytest.fixture(scope="session")
def test_db():
    """Point the app at the test database, create it if needed, and create the tables."""
    main_url = settings.database_url
    try:
        with psycopg.connect(main_url, autocommit=True, connect_timeout=3) as connection:
            exists = connection.execute(
                "SELECT 1 FROM pg_database WHERE datname = 'assistant_test'"
            ).fetchone()
            if not exists:
                connection.execute("CREATE DATABASE assistant_test")
    except psycopg.OperationalError:
        pytest.skip("Database is not running. Start it with: docker compose up -d")

    settings.database_url = _test_database_url()
    from app.database import init_db

    init_db()
    yield
    settings.database_url = main_url


@pytest.fixture
def clean_db(test_db):
    """Empty the test database before a test."""
    from app.database import clear_all

    clear_all()
