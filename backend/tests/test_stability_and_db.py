"""Stability tests for PostgreSQL schema parity, dialect compilation, and SQLite prod/Vercel guard."""

from pathlib import Path
import re

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.config import Settings
from app.models.entities import Base


def test_sqlite_refused_in_production_and_vercel_but_allowed_in_dev(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)

    dev = Settings(app_env="development", database_url="sqlite:///./fare_dev.db")
    assert dev.effective_database_url == "sqlite:///./fare_dev.db"

    with pytest.raises(ValueError, match="SQLite"):
        Settings(
            app_env="production",
            database_url="sqlite:///./fare_dev.db",
            jwt_secret_key="real-jwt-secret-value-32-chars-minimum",
            affiliate_webhook_secret="real-webhook-secret-value-123456",
            admin_api_key="real-admin-key-value-123456",
        )

    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(ValueError, match="SQLite"):
        Settings(
            app_env="development",
            database_url="",
            jwt_secret_key="real-jwt-secret-value-32-chars-minimum",
            affiliate_webhook_secret="real-webhook-secret-value-123456",
            admin_api_key="real-admin-key-value-123456",
        )


def test_postgres_dialect_uses_uuid_and_jsonb_and_matches_schema_sql():
    pg_dialect = postgresql.dialect()
    schema_path = Path(__file__).resolve().parents[1] / "db" / "schema.sql"
    schema_sql = schema_path.read_text(encoding="utf-8")

    # Verify every SQLAlchemy table and column exists in schema.sql
    for table_name, table in Base.metadata.tables.items():
        match = re.search(
            rf"CREATE TABLE IF NOT EXISTS {re.escape(table_name)}\s*\((.*?)\);",
            schema_sql,
            flags=re.DOTALL | re.IGNORECASE,
        )
        assert match is not None, f"Table {table_name} missing in backend/db/schema.sql"
        table_ddl = match.group(1)
        for col in table.columns:
            assert re.search(rf"\b{re.escape(col.name)}\b", table_ddl), (
                f"Column {table_name}.{col.name} missing in backend/db/schema.sql"
            )

        # Compile CREATE TABLE for PostgreSQL and check UUID/JSONB types
        pg_create = str(CreateTable(table).compile(dialect=pg_dialect))
        if "id" in table.columns:
            assert "id UUID" in pg_create
        if "user_id" in table.columns:
            assert "user_id UUID" in pg_create
        if table_name == "comparison_snapshots":
            assert "payload_json JSONB" in pg_create
        if table_name == "analytics_events":
            assert "properties_json JSONB" in pg_create
