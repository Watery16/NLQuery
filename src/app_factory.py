from __future__ import annotations

import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv

from src.csv_ingestor import CSVIngestor
from src.db import get_connection, init_db
from src.llm_adapter import LLMAdapter
from src.query_service import QueryService
from src.schema_manager import SchemaManager
from src.sql_validator import SQLValidator


class MissingLLMAdapter:
    def translate(self, user_query, schema):
        raise RuntimeError("OPENAI_API_KEY is not set")


def default_db_path() -> str:
    return os.getenv(
        "NLQUERY_DB_PATH",
        str(Path(tempfile.gettempdir()) / "nlquery_app.db"),
    )


def default_error_log_path() -> str:
    return os.getenv(
        "NLQUERY_ERROR_LOG_PATH",
        str(Path(tempfile.gettempdir()) / "nlquery_error_log.txt"),
    )


def build_services(
    db_path: str | None = None,
    error_log_path: str | None = None,
):
    load_dotenv()

    resolved_db_path = db_path or default_db_path()
    resolved_error_log_path = error_log_path or default_error_log_path()

    conn = get_connection(resolved_db_path)
    init_db(conn)

    schema_manager = SchemaManager(conn)
    ingestor = CSVIngestor(conn, schema_manager, resolved_error_log_path)
    validator = SQLValidator(schema_manager.get_all_schemas())

    api_key = os.getenv("DEEPSEEK_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")
    llm_adapter = LLMAdapter(api_key=api_key) if api_key else MissingLLMAdapter()

    query_service = QueryService(
        conn=conn,
        schema_manager=schema_manager,
        llm_adapter=llm_adapter,
        validator=validator,
        error_log_path=resolved_error_log_path,
    )

    return {
        "conn": conn,
        "schema_manager": schema_manager,
        "ingestor": ingestor,
        "validator": validator,
        "query_service": query_service,
        "db_path": resolved_db_path,
        "error_log_path": resolved_error_log_path,
    }
