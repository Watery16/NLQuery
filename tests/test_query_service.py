import sqlite3
from unittest.mock import MagicMock

import pytest

from src.db import init_db
from src.llm_adapter import LLMError
from src.query_service import QueryService
from src.schema_manager import SchemaManager
from src.sql_validator import SQLValidator


@pytest.fixture
def service(tmp_path):
    conn = sqlite3.connect(":memory:")
    init_db(conn)
    conn.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            name TEXT,
            age INTEGER
        )
        """
    )
    conn.execute("INSERT INTO users VALUES (1, 'Alice', 30), (2, 'Bob', 25)")
    conn.commit()

    schema_manager = SchemaManager(conn)
    validator = SQLValidator(schema_manager.get_all_schemas())
    mock_llm = MagicMock()

    service = QueryService(
        conn=conn,
        schema_manager=schema_manager,
        llm_adapter=mock_llm,
        validator=validator,
        error_log_path=tmp_path / "error_log.txt",
    )
    return service, mock_llm


def test_valid_nl_query_returns_rows(service):
    query_service, llm = service
    llm.translate.return_value = "SELECT * FROM users WHERE age > 27"

    result = query_service.query("users older than 27")

    assert result.error is None
    assert len(result.rows) == 1
    assert result.rows[0][1] == "Alice"


def test_invalid_sql_from_llm_is_blocked(service):
    query_service, llm = service
    llm.translate.return_value = "DROP TABLE users"

    result = query_service.query("delete everything")

    assert result.error is not None
    assert "Validation failed" in result.error
    assert query_service.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2


def test_llm_error_returns_error_result(service):
    query_service, llm = service
    llm.translate.side_effect = LLMError("API failed")

    result = query_service.query("anything")

    assert result.error is not None
    assert "LLM error" in result.error


def test_raw_valid_sql(service):
    query_service, _ = service
    result = query_service.query_raw("SELECT name, age FROM users")

    assert result.error is None
    assert result.columns == ["name", "age"]
    assert len(result.rows) == 2


def test_raw_invalid_sql_blocked(service):
    query_service, _ = service
    result = query_service.query_raw("DROP TABLE users")

    assert result.error is not None


def test_list_tables(service):
    query_service, _ = service
    assert query_service.list_tables() == ["users"]
