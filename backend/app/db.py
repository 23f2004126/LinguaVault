from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.models import Base


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return database_url


settings = get_settings()
database_url = normalize_database_url(settings.database_url)
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}

engine = create_engine(database_url, future=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def is_postgres_database() -> bool:
    return engine.dialect.name == "postgresql"


def get_table_names() -> list[str]:
    if is_postgres_database():
        query = text(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
        )
    else:
        query = text("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")

    with engine.begin() as connection:
        rows = connection.execute(query).scalars().all()
    return list(rows)


def get_column_names(table_name: str) -> list[str]:
    if is_postgres_database():
        query = text(
            "SELECT column_name "
            "FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = :table_name "
            "ORDER BY ordinal_position"
        )
    else:
        query = text(f"PRAGMA table_info({table_name})")

    with engine.begin() as connection:
        if is_postgres_database():
            return list(connection.execute(query, {"table_name": table_name}).scalars().all())
        rows = connection.execute(query).all()
        return [row[1] for row in rows]


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    source_columns = set(get_column_names("sources"))
    if "user_id" not in source_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE sources ADD COLUMN user_id VARCHAR(64)"))
    if "status_detail" not in source_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE sources ADD COLUMN status_detail VARCHAR(255)"))
    if "progress" not in source_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE sources ADD COLUMN progress INTEGER"))
    if "chunk_count" not in source_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE sources ADD COLUMN chunk_count INTEGER"))
    if "processing_error" not in source_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE sources ADD COLUMN processing_error TEXT"))

    history_columns = set(get_column_names("history"))
    if "user_id" not in history_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE history ADD COLUMN user_id VARCHAR(64)"))

    chunk_columns = set(get_column_names("chunks"))
    if "embedding_json" not in chunk_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE chunks ADD COLUMN embedding_json TEXT"))
    if is_postgres_database():
        with engine.begin() as connection:
            try:
                connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            except SQLAlchemyError:
                pass
        chunk_columns = set(get_column_names("chunks"))
        if "embedding_vector" not in chunk_columns:
            with engine.begin() as connection:
                try:
                    connection.execute(text("ALTER TABLE chunks ADD COLUMN embedding_vector vector"))
                except SQLAlchemyError:
                    pass
