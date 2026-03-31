import sqlite3

import pandas as pd

from src.models import ColumnSchema, TableSchema


class SchemaManager:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_all_schemas(self) -> dict[str, TableSchema]:
        schemas: dict[str, TableSchema] = {}
        for table_name in self._get_table_names():
            schema = self.get_schema(table_name)
            if schema is not None:
                schemas[table_name] = schema
        return schemas

    def get_schema(self, table_name: str) -> TableSchema | None:
        rows = self.conn.execute(
            f"PRAGMA table_info({self._quote_identifier(table_name)})"
        ).fetchall()
        if not rows:
            return None

        columns = [
            ColumnSchema(
                name=row[1],
                dtype=self._normalize_sqlite_type(row[2]),
            )
            for row in rows
        ]
        return TableSchema(name=table_name, columns=columns)

    def infer_from_dataframe(self, df: pd.DataFrame, table_name: str) -> TableSchema:
        columns: list[ColumnSchema] = []
        for column_name, dtype in df.dtypes.items():
            normalized_name = column_name.strip().lower()
            if normalized_name == "id":
                continue
            columns.append(
                ColumnSchema(
                    name=normalized_name,
                    dtype=self._map_dtype(str(dtype)),
                )
            )
        return TableSchema(name=table_name.strip().lower(), columns=columns)

    def create_table(self, schema: TableSchema) -> None:
        column_defs = ["id INTEGER PRIMARY KEY AUTOINCREMENT"]
        for column in schema.columns:
            column_defs.append(
                f"{self._quote_identifier(column.name)} {column.dtype}"
            )

        sql = (
            f"CREATE TABLE IF NOT EXISTS {self._quote_identifier(schema.name)} "
            f"({', '.join(column_defs)})"
        )
        self.conn.execute(sql)
        self.conn.commit()

    def match(self, inferred: TableSchema, existing: TableSchema) -> bool:
        inferred_columns = {
            column.name: column.dtype
            for column in inferred.columns
            if column.name != "id"
        }
        existing_columns = {
            column.name: column.dtype
            for column in existing.columns
            if column.name != "id"
        }
        return inferred_columns == existing_columns

    def format_for_prompt(self, schema: dict[str, TableSchema]) -> str:
        lines: list[str] = []
        for table_name in sorted(schema):
            table = schema[table_name]
            columns = ", ".join(
                f"{column.name} {column.dtype}" for column in table.columns
            )
            lines.append(f"- {table.name} ({columns})")
        return "\n".join(lines)

    def _map_dtype(self, pandas_dtype: str) -> str:
        dtype = pandas_dtype.lower()
        if dtype.startswith("int") or dtype.startswith("uint") or dtype == "bool":
            return "INTEGER"
        if dtype.startswith("float"):
            return "REAL"
        return "TEXT"

    def _normalize_sqlite_type(self, raw_type: str) -> str:
        normalized = raw_type.upper().split("(")[0].strip()
        if normalized in {"INTEGER", "INT", "BIGINT", "SMALLINT", "BOOLEAN"}:
            return "INTEGER"
        if normalized in {"REAL", "FLOAT", "DOUBLE", "DOUBLE PRECISION", "NUMERIC"}:
            return "REAL"
        return "TEXT"

    def _get_table_names(self) -> list[str]:
        rows = self.conn.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
              AND name NOT IN ('ingested_files', 'table_registry', 'column_registry')
            ORDER BY name
            """
        ).fetchall()
        return [row[0] for row in rows]

    def _quote_identifier(self, name: str) -> str:
        escaped = name.replace('"', '""')
        return f'"{escaped}"'
