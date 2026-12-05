"""Motor SQLAlchemy: PostgreSQL en el VPS, SQLite en tests."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool, StaticPool

_DEFAULT_SQLITE = Path(__file__).resolve().parents[2] / "lab" / "data" / "lab.sqlite"


def sqlite_file_from_path(path: Path) -> Path:
    path = Path(path)
    if path.suffix.lower() in {".sqlite", ".db"}:
        return path
    if path.suffix.lower() == ".json":
        return path.with_suffix(".sqlite")
    if path.suffix:
        return path.with_suffix(".sqlite")
    return path / "lab.sqlite"


def database_url(path: Optional[Path] = None) -> str:
    env = os.environ.get("TESIS_DATABASE_URL", "").strip()
    if env and path is None:
        return env
    if path is not None:
        file_path = sqlite_file_from_path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{file_path.as_posix()}"
    env_path = os.environ.get("TESIS_LAB_PATH", "").strip()
    if env_path:
        file_path = sqlite_file_from_path(Path(env_path))
        file_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{file_path.as_posix()}"
    _DEFAULT_SQLITE.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{_DEFAULT_SQLITE.as_posix()}"


def dialect_name(url: str) -> str:
    if url.startswith("postgresql"):
        return "postgresql"
    if url.startswith("sqlite"):
        return "sqlite"
    return url.split(":", 1)[0]


def make_engine(url: Optional[str] = None) -> Engine:
    target = url or database_url()
    # SQLAlchemy reciente resuelve postgresql:// → psycopg (v3). En el VPS usamos psycopg2.
    if target.startswith("postgresql://"):
        target = "postgresql+psycopg2://" + target[len("postgresql://") :]
    kwargs: dict = {"future": True, "pool_pre_ping": True}
    if target.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in target or target.endswith("sqlite://"):
            kwargs["poolclass"] = StaticPool
        else:
            kwargs["poolclass"] = NullPool
    engine = create_engine(target, **kwargs)

    if target.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def ping_engine(engine: Engine) -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
