"""
Database engine, session dependency, and table creation for MailPhish.

The URL comes from DATABASE_URL (PostgreSQL via the psycopg 3 driver). The
default targets a local Postgres for `fastapi dev`; in the container,
compose.yaml overrides it to point at the `db` service. Example:
"postgresql+psycopg://mailphish:mailphish@localhost:5432/mailphish".
"""

import os
from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from . import models  # noqa: F401  (registers tables on SQLModel.metadata)

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg://mailphish:mailphish@localhost:5432/mailphish",
)

# pool_pre_ping recycles connections dropped by the server (common with Postgres
# behind a restart or idle timeout) instead of failing the request.
engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)


def init_db() -> None:
    """Create any tables that don't exist yet. Idempotent — safe on every boot."""
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """FastAPI dependency: yields a session and closes it after the request."""
    with Session(engine) as session:
        yield session