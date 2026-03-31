from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from src.llm_adapter import LLMError
from src.models import QueryResult
from src.schema_manager import SchemaManager
from src.sql_validator import SQLValidator


class QueryService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        schema_manager: SchemaManager,
        llm_adapter,
        validator: SQLValidator,
        error_log_path: str = "error_log.txt",
    ):
        self.conn = conn
        self.schema_manager = schema_manager
        self.llm_adapter = llm_adapter
        self.validator = validator
        self.error_log_path = Path(error_log_path)

    def query(self, user_input: str) -> QueryResult:
        schema = self.schema_manager.get_all_schemas()
        self.validator.update_schema(schema)

        try:
            raw_sql = self.llm_adapter.translate(user_input, schema)
        except LLMError as exc:
            self._log_error(f"LLM error for query '{user_input}': {exc}")
            return QueryResult(columns=[], rows=[], sql_executed="", error=f"LLM error: {exc}")
        except Exception as exc:
            self._log_error(f"Unexpected LLM error for query '{user_input}': {exc}")
            return QueryResult(columns=[], rows=[], sql_executed="", error=f"LLM error: {exc}")

        validation = self.validator.validate(raw_sql)
        if not validation.is_valid:
            self._log_error(f"Validation failed for SQL '{raw_sql}': {validation.error}")
            return QueryResult(
                columns=[],
                rows=[],
                sql_executed=raw_sql,
                error=f"Validation failed: {validation.error}",
            )

        return self._execute(raw_sql)

    def query_raw(self, sql: str) -> QueryResult:
        schema = self.schema_manager.get_all_schemas()
        self.validator.update_schema(schema)

        validation = self.validator.validate(sql)
        if not validation.is_valid:
            self._log_error(f"Validation failed for raw SQL '{sql}': {validation.error}")
            return QueryResult(
                columns=[],
                rows=[],
                sql_executed=sql,
                error=f"Validation failed: {validation.error}",
            )

        return self._execute(sql)

    def list_tables(self) -> list[str]:
        return sorted(self.schema_manager.get_all_schemas().keys())

    def _execute(self, sql: str) -> QueryResult:
        try:
            cursor = self.conn.execute(sql)
            columns = [description[0] for description in cursor.description or []]
            rows = cursor.fetchall()
            return QueryResult(columns=columns, rows=rows, sql_executed=sql)
        except sqlite3.DatabaseError as exc:
            self._log_error(f"Database error for SQL '{sql}': {exc}")
            return QueryResult(
                columns=[],
                rows=[],
                sql_executed=sql,
                error=f"Database error: {exc}",
            )

    def _log_error(self, message: str) -> None:
        self.error_log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.error_log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(f"{datetime.now(timezone.utc).isoformat()} {message}\n")
