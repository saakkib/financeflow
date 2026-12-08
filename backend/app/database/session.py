"""Database engine, session factory, and schema initialization utilities."""

from pathlib import Path
from typing import Generator, Tuple

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config.logging_config import get_logger
from app.config.settings import get_settings

logger = get_logger("database")


class Base(DeclarativeBase):
    """Declarative base for all FinanceFlow ORM models."""


def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    """Enable foreign keys and WAL mode when running on SQLite fallback."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.close()


def create_db_engine(database_url: str | None = None) -> Tuple[Engine, str]:
    """
    Build SQLAlchemy engine targeting PostgreSQL by default.
    Falls back to SQLite only when ALLOW_SQLITE_FALLBACK=true and PostgreSQL fails.
    """
    settings = get_settings()
    target_url = database_url or settings.database_url
    if target_url.startswith("postgres://"):
        target_url = target_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif target_url.startswith("postgresql://"):
        target_url = target_url.replace("postgresql://", "postgresql+psycopg://", 1)

    if target_url.startswith("sqlite"):
        sqlite_engine = create_engine(
            target_url,
            connect_args={"check_same_thread": False},
            future=True,
        )
        event.listen(sqlite_engine, "connect", _configure_sqlite_pragmas)
        return sqlite_engine, "sqlite"

    urls_to_try = [target_url]
    if target_url.startswith("postgresql+psycopg://"):
        urls_to_try.append(target_url.replace("postgresql+psycopg://", "postgresql+pg8000://", 1))

    last_exc: Exception | None = None
    for candidate_url in urls_to_try:
        try:
            connect_args = {"timeout": 3} if "pg8000" in candidate_url else {"connect_timeout": 3}
            pg_engine = create_engine(
                candidate_url,
                pool_size=10,
                max_overflow=20,
                pool_pre_ping=True,
                connect_args=connect_args,
                future=True,
            )
            with pg_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return pg_engine, "postgresql"
        except Exception as exc:
            last_exc = exc

    assert last_exc is not None
    if not settings.allow_sqlite_fallback:
        logger.error("PostgreSQL connection failed and SQLite fallback is disabled: %s", last_exc)
        raise last_exc
    fallback_path = Path(settings.sqlite_fallback_path)
    fallback_path.parent.mkdir(parents=True, exist_ok=True)
    logger.warning(
        "PostgreSQL unavailable (%s). Using documented local SQLite fallback at %s",
        last_exc,
        fallback_path,
    )
    sqlite_engine = create_engine(
        f"sqlite:///{fallback_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    event.listen(sqlite_engine, "connect", _configure_sqlite_pragmas)
    return sqlite_engine, "sqlite"


_engine: Engine | None = None
_backend_kind: str | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine_and_kind() -> Tuple[Engine, str]:
    """Lazily initialize and return the singleton engine and dialect kind."""
    global _engine, _backend_kind, _SessionLocal
    if _engine is None:
        _engine, _backend_kind = create_db_engine()
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
    return _engine, _backend_kind or "postgresql"


def get_session_factory() -> sessionmaker[Session]:
    """Return initialized SQLAlchemy sessionmaker."""
    get_engine_and_kind()
    assert _SessionLocal is not None
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def initialize_database(project_root: Path | None = None) -> str:
    """
    Create tables and indexes.
    Uses canonical database/schema.sql + database/indexes.sql on PostgreSQL,
    and SQLAlchemy metadata on SQLite fallback.
    """
    from app.models import entities  # noqa: F401 - registers all ORM tables

    engine, kind = get_engine_and_kind()
    root = project_root or Path(__file__).resolve().parents[3]

    if kind == "postgresql":
        try:
            schema_sql = (root / "database" / "schema.sql").read_text(encoding="utf-8")
            indexes_sql = (root / "database" / "indexes.sql").read_text(encoding="utf-8")
            raw_conn = engine.raw_connection()
            try:
                with raw_conn.cursor() as cur:
                    cur.execute(schema_sql)
                    cur.execute(indexes_sql)
                raw_conn.commit()
            finally:
                raw_conn.close()
            logger.info("Initialized PostgreSQL schema and indexes from SQL DDL files.")
        except Exception as exc:
            logger.warning(
                "Multi-statement SQL DDL init failed (%s); falling back to SQLAlchemy metadata.",
                exc,
            )
            Base.metadata.create_all(bind=engine)
            indexes_path = root / "database" / "indexes.sql"
            if indexes_path.exists():
                indexes_sql = indexes_path.read_text(encoding="utf-8")
                with engine.begin() as conn:
                    for stmt in indexes_sql.split(";"):
                        cleaned = "\n".join(
                            line for line in stmt.splitlines() if not line.strip().startswith("--")
                        ).strip()
                        if cleaned:
                            conn.execute(text(cleaned))
            logger.info("Initialized PostgreSQL schema and indexes via SQLAlchemy fallback.")
    else:
        Base.metadata.create_all(bind=engine)
        indexes_path = root / "database" / "indexes.sql"
        if indexes_path.exists():
            indexes_sql = indexes_path.read_text(encoding="utf-8")
            with engine.begin() as conn:
                for stmt in indexes_sql.split(";"):
                    cleaned = "\n".join(
                        line for line in stmt.splitlines() if not line.strip().startswith("--")
                    ).strip()
                    if cleaned:
                        conn.execute(text(cleaned))
        logger.info("Initialized SQLite fallback schema and indexes.")

    return kind


def check_database_health() -> dict:
    """Execute a safe parameterized health probe against the active database."""
    try:
        engine, kind = get_engine_and_kind()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"connected": True, "dialect": kind, "error": None}
    except Exception as exc:
        return {"connected": False, "dialect": "unknown", "error": str(exc)}
