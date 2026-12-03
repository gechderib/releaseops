import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import engine
from app.models import Base


@pytest.fixture(scope="session", autouse=True)
def _schema():
    """Tests run against a real Postgres+pgvector instance (set DATABASE_URL,
    e.g. to the docker-compose 'db' service or a local instance with the
    vector extension available) -- pgvector's column type cannot be emulated
    by SQLite, so this is a deliberate scaffold trade-off, not an oversight.

    Deliberately does NOT drop the schema afterwards: if DATABASE_URL points
    at a shared dev/demo database (e.g. the docker-compose stack), tearing
    down the schema at session end would destroy that data. create_all is
    idempotent, so running the suite against a fresh database still works."""
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
    yield


@pytest.fixture()
def db() -> Session:
    """Each test gets its own transaction, rolled back afterwards, so tests
    don't need to manage cleanup or run in any particular order."""
    connection = engine.connect()
    transaction = connection.begin()
    # join_transaction_mode="create_savepoint" means app code's own
    # session.commit() calls (e.g. in app.policy.engine) only release a
    # SAVEPOINT, leaving the outer transaction open for us to roll back here.
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
