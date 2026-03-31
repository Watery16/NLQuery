import sqlite3
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from src.csv_ingestor import CSVIngestor
from src.db import init_db
from src.models import ConflictResolution
from src.schema_manager import SchemaManager


@pytest.fixture
def conn():
    connection = sqlite3.connect(":memory:")
    init_db(connection)
    return connection


@pytest.fixture
def ingestor(conn, tmp_path):
    schema_manager = SchemaManager(conn)
    return CSVIngestor(conn, schema_manager, error_log_path=tmp_path / "error_log.txt")


def make_csv(tmp_path: Path, data: dict, filename: str) -> str:
    path = tmp_path / filename
    pd.DataFrame(data).to_csv(path, index=False)
    return str(path)


def test_creates_new_table(ingestor, conn, tmp_path):
    csv_path = make_csv(tmp_path, {"product": ["A"], "revenue": [100.0]}, "sales.csv")
    result = ingestor.ingest(csv_path)

    assert result.action == "created"
    assert result.rows_inserted == 1
    assert result.table_name == "sales"
    assert conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == 1


def test_appends_compatible_csv(ingestor, conn, tmp_path):
    csv_path_one = make_csv(tmp_path, {"name": ["Alice"], "age": [30]}, "users.csv")
    csv_path_two = make_csv(tmp_path, {"name": ["Bob"], "age": [25]}, "users2.csv")

    ingestor.ingest(csv_path_one)
    Path(csv_path_two).replace(tmp_path / "users.csv")
    result = ingestor.ingest(str(tmp_path / "users.csv"))

    assert result.action == "appended"
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2


def test_conflict_skip(ingestor, tmp_path):
    ingestor.ingest(make_csv(tmp_path, {"name": ["Alice"]}, "users.csv"))
    result = ingestor.ingest(
        make_csv(tmp_path, {"email": ["a@b.com"]}, "users.csv"),
        on_conflict=ConflictResolution.SKIP,
    )

    assert result.action == "skipped"
    assert result.rows_inserted == 0


def test_conflict_overwrite(ingestor, conn, tmp_path):
    ingestor.ingest(make_csv(tmp_path, {"name": ["Alice"]}, "users.csv"))
    result = ingestor.ingest(
        make_csv(tmp_path, {"email": ["a@b.com"]}, "users.csv"),
        on_conflict=ConflictResolution.OVERWRITE,
    )

    assert result.action == "created"
    columns = [row[1] for row in conn.execute("PRAGMA table_info(users)")]
    assert "email" in columns
    assert "name" not in columns


def test_conflict_rename(ingestor, conn, tmp_path):
    ingestor.ingest(make_csv(tmp_path, {"name": ["Alice"]}, "users.csv"))
    result = ingestor.ingest(
        make_csv(tmp_path, {"email": ["a@b.com"]}, "users.csv"),
        on_conflict=ConflictResolution.RENAME,
    )

    assert result.action == "created"
    assert "users_1" in result.message
    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    }
    assert "users" in tables
    assert "users_1" in tables


def test_records_ingest_metadata(ingestor, conn, tmp_path):
    ingestor.ingest(make_csv(tmp_path, {"name": ["Alice"]}, "users.csv"))

    row = conn.execute(
        "SELECT filename, table_name, action, rows_inserted FROM ingested_files"
    ).fetchone()
    assert row == ("users.csv", "users", "created", 1)


def test_no_to_sql_used():
    assert "to_sql" not in Path("src/csv_ingestor.py").read_text(encoding="utf-8")
