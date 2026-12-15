"""SQLite bağlantısı, şema oluşturma/yükseltme ve oturum fabrikası."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from database.models.base import Base, new_client_id
from database.models.tables import SchemaMeta, UserProgress

# 1: Aşama 3 şeması. 2: eşitleme alanları (client_id, settings_updated_at) ve sync_outbox.
SCHEMA_VERSION = "2"
SCHEMA_VERSION_KEY = "schema_version"

# Sürüm 1 veritabanlarına eklenecek sütunlar: (tablo, sütun, SQL tipi)
_ADDED_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("user_progress", "settings_updated_at", "DATETIME"),
    ("study_sessions", "client_id", "VARCHAR(36)"),
    ("user_exam_results", "client_id", "VARCHAR(36)"),
)
_CLIENT_ID_TABLES = ("study_sessions", "user_exam_results")


def create_db_engine(db_path: Path) -> Engine:
    """Dosya tabanlı SQLite engine'i. Her bağlantıda yabancı anahtar ve WAL açılır."""
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _configure_connection(dbapi_connection, _record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.execute("PRAGMA busy_timeout = 5000")
        cursor.close()

    return engine


def _upgrade_schema(engine: Engine) -> None:
    """Eski sürüm veritabanlarına eksik sütunları ekler ve kimlikleri doldurur."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table, column, sql_type in _ADDED_COLUMNS:
            if table not in tables:
                continue
            existing = {c["name"] for c in inspector.get_columns(table)}
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}"))

        for table in _CLIENT_ID_TABLES:
            if table not in tables:
                continue
            missing = conn.execute(text(f"SELECT id FROM {table} WHERE client_id IS NULL")).fetchall()
            for (row_id,) in missing:
                conn.execute(
                    text(f"UPDATE {table} SET client_id = :cid WHERE id = :rid"),
                    {"cid": new_client_id(), "rid": row_id},
                )
            conn.execute(text(
                f"CREATE UNIQUE INDEX IF NOT EXISTS ux_{table}_client_id ON {table} (client_id)"
            ))


def initialize_schema(engine: Engine) -> None:
    """Şemayı oluşturur ya da sürüm 1'den yükseltir. Tekrar çağrılabilir."""
    _upgrade_schema(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        if session.get(UserProgress, 1) is None:
            session.add(UserProgress(id=1))
        meta = session.get(SchemaMeta, SCHEMA_VERSION_KEY)
        if meta is None:
            session.add(SchemaMeta(key=SCHEMA_VERSION_KEY, value=SCHEMA_VERSION))
        else:
            meta.value = SCHEMA_VERSION
        session.commit()


def required_table_names() -> frozenset[str]:
    return frozenset(Base.metadata.tables.keys())


def existing_table_names(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
