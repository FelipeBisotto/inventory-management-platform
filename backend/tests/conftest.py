"""Test fixtures.

Integration tests run against a real PostgreSQL database (TEST_DATABASE_URL), because the code
relies on PostgreSQL features: row locks, functional unique indexes, `unaccent` and time zones.
Each test runs inside a transaction that is rolled back afterwards, so tests are isolated and
fast even though services call `commit()`.
"""

import os
from collections.abc import Iterator
from decimal import Decimal

import pytest

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/inventory_test"
)
os.environ.setdefault("LOG_JSON", "false")
os.environ.setdefault("LOG_LEVEL", "WARNING")

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import engine, get_session
from app.main import app
from app.models import Product


@pytest.fixture(scope="session")
def _migrated_database() -> None:
    """Applies the real migrations once, so the tests also prove the migrations work."""
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    config = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    config.set_main_option(
        "script_location", os.path.join(os.path.dirname(__file__), "..", "migrations")
    )
    command.upgrade(config, "head")


@pytest.fixture
def session(_migrated_database: None) -> Iterator[Session]:
    connection = engine.connect()
    transaction = connection.begin()
    # Service-level commits become SAVEPOINT releases inside the outer transaction.
    db = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def settings():  # type: ignore[no-untyped-def]
    return get_settings()


@pytest.fixture
def make_product(session: Session):  # type: ignore[no-untyped-def]
    counter = {"n": 0}

    def factory(**overrides: object) -> Product:
        counter["n"] += 1
        data: dict[str, object] = {
            "name": f"Product {counter['n']}",
            "description": "Test product",
            "category": "Test",
            "unit_price": Decimal("10.00"),
            "quantity": 10,
        }
        data.update(overrides)
        product = Product(**data)
        session.add(product)
        session.flush()
        return product

    return factory
