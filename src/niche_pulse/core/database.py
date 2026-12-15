"""Database engine factory, schema initialization, and session management."""

from collections.abc import Iterator
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """Enforce foreign-key constraints on every SQLite connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_db_engine(database_url: str, *, echo: bool = False) -> Engine:
    """Create a SQLAlchemy engine configured for SQLite or PostgreSQL.

    Args:
        database_url: Database connection URL (e.g., `sqlite:///./niche_pulse.db`
            or `postgresql+psycopg://...`).
        echo: Whether to log executed SQL statements.

    Returns:
        Configured SQLAlchemy Engine instance.
    """
    is_sqlite = database_url.startswith("sqlite")
    engine_kwargs: dict[str, Any] = {"echo": echo}

    if is_sqlite:
        engine_kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in database_url:
            engine_kwargs["poolclass"] = StaticPool

    engine = create_engine(database_url, **engine_kwargs)
    if is_sqlite:
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


def init_db(engine: Engine) -> None:
    """Create all registered SQLModel tables on the target database engine."""
    import niche_pulse.domain.models  # noqa: F401  # Register SQLModel table metadata

    SQLModel.metadata.create_all(engine)


def get_session(engine: Engine) -> Iterator[Session]:
    """Yield a transactional SQLModel session bound to the provided engine."""
    with Session(engine) as session:
        yield session
