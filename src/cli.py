from __future__ import annotations

from src.app_factory import build_services
from src.csv_ingestor import CSVIngestor
from src.query_service import QueryService


class CLI:
    def __init__(self, query_service: QueryService, ingestor: CSVIngestor):
        self.query_service = query_service
        self.ingestor = ingestor

    def run(self) -> None:
        print("NLQuery - type 'load <file.csv>', 'tables', 'sql <SELECT ...>', or 'exit'")
        while True:
            try:
                raw = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if not raw:
                continue
            if raw.lower() == "exit":
                break
            if raw.lower() == "tables":
                self._handle_tables()
                continue
            if raw.lower().startswith("load "):
                self._handle_load(raw[5:].strip())
                continue
            if raw.lower().startswith("sql "):
                self._handle_raw_sql(raw[4:].strip())
                continue
            self._handle_query(raw)

    def _handle_tables(self) -> None:
        tables = self.query_service.list_tables()
        if not tables:
            print("No tables loaded.")
            return
        for table in tables:
            print(table)

    def _handle_load(self, filepath: str) -> None:
        try:
            result = self.ingestor.ingest(filepath)
        except Exception as exc:
            self._print_error(str(exc))
            return
        print(
            f"Loaded {result.rows_inserted} rows into '{result.table_name}' ({result.action})"
            + (f" - {result.message}" if result.message else "")
        )

    def _handle_raw_sql(self, sql: str) -> None:
        result = self.query_service.query_raw(sql)
        self._print_query_result(result)

    def _handle_query(self, user_input: str) -> None:
        result = self.query_service.query(user_input)
        self._print_query_result(result)

    def _print_query_result(self, result) -> None:
        if result.error:
            self._print_error(result.error)
            return
        print(f"Generated SQL: {result.sql_executed}")
        self._print_table(result.columns, result.rows)

    def _print_table(self, columns: list[str], rows: list[tuple]) -> None:
        if not columns:
            print("(no columns)")
            return

        widths = [len(column) for column in columns]
        for row in rows:
            for index, value in enumerate(row):
                widths[index] = max(widths[index], len(str(value)))

        header = " | ".join(column.ljust(widths[index]) for index, column in enumerate(columns))
        separator = "-+-".join("-" * width for width in widths)
        print(header)
        print(separator)
        for row in rows:
            print(" | ".join(str(value).ljust(widths[index]) for index, value in enumerate(row)))

    def _print_error(self, message: str) -> None:
        print(f"Error: {message}")


def build_cli(db_path: str | None = None) -> CLI:
    services = build_services(db_path=db_path)
    return CLI(
        query_service=services["query_service"],
        ingestor=services["ingestor"],
    )


if __name__ == "__main__":
    build_cli().run()
