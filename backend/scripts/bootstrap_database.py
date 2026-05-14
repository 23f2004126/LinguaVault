from __future__ import annotations

from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal, engine, get_column_names, get_table_names, init_db, is_postgres_database


def main() -> None:
    settings = get_settings()
    init_db()
    tables = get_table_names()

    print(f"database_url={settings.database_url}")
    print(f"dialect={engine.dialect.name}")
    print(f"is_postgres={is_postgres_database()}")
    print(f"tables={','.join(sorted(tables))}")

    if "chunks" in tables:
        chunk_columns = get_column_names("chunks")
        print(f"chunk_columns={','.join(chunk_columns)}")

    if is_postgres_database():
        with SessionLocal() as session:
            extension = session.execute(
                text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            ).scalar_one_or_none()
            print(f"pgvector_enabled={bool(extension)}")


if __name__ == "__main__":
    main()
