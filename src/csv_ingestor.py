from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.models import ConflictResolution, IngestResult, TableSchema
from src.schema_manager import SchemaManager


class CSVIngestor:
    def __init__(
        self,
        conn: sqlite3.Connection,
        schema_manager: SchemaManager,
        error_log_path: str = "error_log.txt",
    ):
        self.conn = conn
        self.schema_manager = schema_manager
        self.error_log_path = Path(error_log_path)

    def ingest(
        self,
        filepath: str,
        on_conflict: ConflictResolution | None = None,
    ) -> IngestResult:
        path = Path(filepath)

        try:
            df = pd.read_csv(path)
            df.columns = [column.strip().lower() for column in df.columns]

            table_name = path.stem.strip().lower()
            inferred = self.schema_manager.infer_from_dataframe(df, table_name)
            existing = self.schema_manager.get_schema(table_name)

            if existing is None:
                self.schema_manager.create_table(inferred)
                return self._insert_rows(path.name, inferred, df, "created")

            if self.schema_manager.match(inferred, existing):
                return self._insert_rows(path.name, inferred, df, "appended")

            resolution = on_conflict or self._ask_user(table_name, inferred, existing)
            return self._resolve_conflict(path.name, inferred, df, resolution)
        except Exception as exc:
            self._log_error(f"CSV ingest failed for {filepath}: {exc}")
            raise

    def _resolve_conflict(
        self,
        filename: str,
        inferred: TableSchema,
        df: pd.DataFrame,
        resolution: ConflictResolution,
    ) -> IngestResult:
        if resolution == ConflictResolution.APPEND:
            return self._insert_rows(filename, inferred, df, "appended")

        if resolution == ConflictResolution.RENAME:
            new_name = self._next_available_name(inferred.name)
            renamed_schema = TableSchema(name=new_name, columns=list(inferred.columns))
            self.schema_manager.create_table(renamed_schema)
            result = self._insert_rows(filename, renamed_schema, df, "created")
            result.message = f"renamed to '{new_name}'"
            return result

        if resolution == ConflictResolution.OVERWRITE:
            with self.conn:
                self.conn.execute(
                    f'DROP TABLE IF EXISTS "{inferred.name.replace(chr(34), chr(34) * 2)}"'
                )
                self._delete_registry_entries(inferred.name)
                self.schema_manager.create_table(inferred)
                return self._insert_rows(filename, inferred, df, "created")

        if resolution == ConflictResolution.SKIP:
            return IngestResult(table_name=inferred.name, rows_inserted=0, action="skipped")

        raise ValueError(f"Unsupported conflict resolution: {resolution}")

    def _insert_rows(
        self,
        filename: str,
        schema: TableSchema,
        df: pd.DataFrame,
        action: str,
    ) -> IngestResult:
        column_names = [column.name for column in schema.columns]
        placeholders = ", ".join(["?"] * len(column_names))
        quoted_columns = ", ".join(self._quote_identifier(name) for name in column_names)
        insert_sql = (
            f"INSERT INTO {self._quote_identifier(schema.name)} "
            f"({quoted_columns}) VALUES ({placeholders})"
        )

        rows = [
            tuple(None if pd.isna(value) else value for value in row)
            for row in df[column_names].itertuples(index=False, name=None)
        ]

        with self.conn:
            if rows:
                self.conn.executemany(insert_sql, rows)
            self._update_registry(schema)
            self._record_ingest(filename, schema.name, action, len(rows))

        return IngestResult(table_name=schema.name, rows_inserted=len(rows), action=action)

    def _next_available_name(self, base_name: str) -> str:
        index = 1
        while self.schema_manager.get_schema(f"{base_name}_{index}") is not None:
            index += 1
        return f"{base_name}_{index}"

    def _record_ingest(
        self,
        filename: str,
        table_name: str,
        action: str,
        rows_inserted: int,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO ingested_files (filename, table_name, action, rows_inserted, ingested_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                filename,
                table_name,
                action,
                rows_inserted,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    def _update_registry(self, schema: TableSchema) -> None:
        now = datetime.now(timezone.utc).isoformat()
        row_count = self.conn.execute(
            f"SELECT COUNT(*) FROM {self._quote_identifier(schema.name)}"
        ).fetchone()[0]

        self.conn.execute(
            """
            INSERT INTO table_registry (table_name, created_at, row_count)
            VALUES (?, ?, ?)
            ON CONFLICT(table_name) DO UPDATE SET row_count = excluded.row_count
            """,
            (schema.name, now, row_count),
        )

        table_id = self.conn.execute(
            "SELECT id FROM table_registry WHERE table_name = ?",
            (schema.name,),
        ).fetchone()[0]

        self.conn.execute("DELETE FROM column_registry WHERE table_id = ?", (table_id,))
        self.conn.executemany(
            """
            INSERT INTO column_registry (table_id, col_name, dtype, position)
            VALUES (?, ?, ?, ?)
            """,
            [
                (table_id, column.name, column.dtype, position)
                for position, column in enumerate(schema.columns, start=1)
            ],
        )

    def _delete_registry_entries(self, table_name: str) -> None:
        row = self.conn.execute(
            "SELECT id FROM table_registry WHERE table_name = ?",
            (table_name,),
        ).fetchone()
        if row is not None:
            self.conn.execute("DELETE FROM column_registry WHERE table_id = ?", (row[0],))
        self.conn.execute("DELETE FROM table_registry WHERE table_name = ?", (table_name,))

    def _ask_user(
        self,
        table_name: str,
        inferred: TableSchema,
        existing: TableSchema,
    ) -> ConflictResolution:
        print(f"Schema conflict for table '{table_name}':")
        print(f"existing columns: {[column.name for column in existing.columns]}")
        print(f"incoming columns: {[column.name for column in inferred.columns]}")
        print("[r] rename  [o] overwrite  [s] skip")

        mapping = {
            "r": ConflictResolution.RENAME,
            "o": ConflictResolution.OVERWRITE,
            "s": ConflictResolution.SKIP,
        }
        while True:
            choice = input("choice: ").strip().lower()
            if choice in mapping:
                return mapping[choice]
            print("Please enter r, o, or s.")

    def _log_error(self, message: str) -> None:
        self.error_log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.error_log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(f"{datetime.now(timezone.utc).isoformat()} {message}\n")

    def _quote_identifier(self, value: str) -> str:
        return f'"{value.replace(chr(34), chr(34) * 2)}"'
