from __future__ import annotations

import re

from src.models import TableSchema, ValidationResult


class SQLValidator:
    FORBIDDEN_PATTERNS = [
        (re.compile(r"--"), "SQL comments are not allowed"),
        (re.compile(r"/\*"), "Block comments are not allowed"),
        (re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|ATTACH|CREATE|REPLACE|PRAGMA)\b", re.IGNORECASE), "Only SELECT queries are allowed"),
    ]

    KEYWORDS = {
        "select", "from", "where", "join", "on", "and", "or", "as", "order", "by",
        "group", "limit", "having", "inner", "left", "right", "full", "outer",
        "desc", "asc", "distinct", "count", "sum", "avg", "min", "max", "like",
        "is", "null", "not", "in", "between"
    }

    def __init__(self, schema: dict[str, TableSchema]):
        self.schema = schema

    def update_schema(self, schema: dict[str, TableSchema]) -> None:
        self.schema = schema

    def validate(self, sql: str) -> ValidationResult:
        statement = sql.strip()
        if not statement:
            return ValidationResult(is_valid=False, error="SQL query cannot be empty")

        semicolon_check = self._validate_semicolons(statement)
        if semicolon_check is not None:
            return semicolon_check

        if not statement.lower().startswith("select"):
            return ValidationResult(is_valid=False, error="Only SELECT queries are allowed")

        for pattern, message in self.FORBIDDEN_PATTERNS:
            if pattern.search(statement):
                return ValidationResult(is_valid=False, error=message)

        tables, aliases = self._extract_tables(statement)
        if not tables:
            return ValidationResult(is_valid=False, error="Query must reference at least one known table")

        for table in tables:
            if table not in self.schema:
                return ValidationResult(is_valid=False, error=f"Unknown table: {table}")

        available_columns = {
            table_name: {column.name for column in table_schema.columns}
            for table_name, table_schema in self.schema.items()
        }

        qualified_columns = self._extract_qualified_columns(statement)
        for qualifier, column in qualified_columns:
            if qualifier not in aliases:
                return ValidationResult(is_valid=False, error=f"Unknown table or alias: {qualifier}")
            table_name = aliases[qualifier]
            if column != "*" and column not in available_columns[table_name]:
                return ValidationResult(is_valid=False, error=f"Unknown column: {qualifier}.{column}")

        unqualified_columns = self._extract_unqualified_columns(statement)
        if len(tables) == 1:
            table_columns = available_columns[tables[0]]
            for column in unqualified_columns:
                if column not in table_columns:
                    return ValidationResult(is_valid=False, error=f"Unknown column: {column}")

        return ValidationResult(is_valid=True)

    def _validate_semicolons(self, sql: str) -> ValidationResult | None:
        semicolon_count = sql.count(";")
        if semicolon_count == 0:
            return None
        if semicolon_count == 1 and sql.endswith(";"):
            return None
        return ValidationResult(is_valid=False, error="Multiple statements are not allowed")

    def _extract_tables(self, sql: str) -> tuple[list[str], dict[str, str]]:
        tables: list[str] = []
        aliases: dict[str, str] = {}

        pattern = re.compile(
            r"\b(FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)"
            r"(?:\s+(?:AS\s+)?"
            r"(?!ON\b|WHERE\b|JOIN\b|ORDER\b|GROUP\b|LIMIT\b|INNER\b|LEFT\b|RIGHT\b|FULL\b)"
            r"([A-Za-z_][A-Za-z0-9_]*))?",
            flags=re.IGNORECASE,
        )

        for match in pattern.finditer(sql):
            table_name = match.group(2)
            alias = match.group(3)
            normalized_table = table_name.lower()
            tables.append(normalized_table)
            aliases[normalized_table] = normalized_table
            if alias:
                normalized_alias = alias.lower()
                if normalized_alias not in {"on", "where", "join", "order", "group", "limit", "inner", "left", "right", "full"}:
                    aliases[normalized_alias] = normalized_table
        return tables, aliases

    def _extract_qualified_columns(self, sql: str) -> list[tuple[str, str]]:
        cleaned = self._strip_string_literals(sql)
        return [
            (qualifier.lower(), column.lower())
            for qualifier, column in re.findall(
                r"\b([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*|\*)\b",
                cleaned,
            )
        ]

    def _extract_unqualified_columns(self, sql: str) -> set[str]:
        select_match = re.search(
            r"\bSELECT\b(?P<select>.+?)\bFROM\b(?P<rest>.+)",
            sql,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if not select_match:
            return set()

        cleaned_sql = self._strip_string_literals(sql)
        cleaned_sql = re.sub(r"\b[A-Za-z_][A-Za-z0-9_]*\.([A-Za-z_][A-Za-z0-9_]*)\b", "", cleaned_sql)
        identifiers = set(
            token.lower()
            for token in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", cleaned_sql)
            if token.lower() not in self.KEYWORDS
        )

        function_names = {
            match.lower()
            for match in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", cleaned_sql)
        }
        identifiers.difference_update(function_names)

        alias_names = {
            alias.lower()
            for alias in re.findall(r"\bAS\s+([A-Za-z_][A-Za-z0-9_]*)\b", cleaned_sql, flags=re.IGNORECASE)
        }
        identifiers.difference_update(alias_names)

        table_names, aliases = self._extract_tables(sql)
        identifiers.difference_update(table_names)
        identifiers.difference_update(aliases.keys())

        return {token for token in identifiers if not token.isdigit()}

    def _strip_string_literals(self, sql: str) -> str:
        return re.sub(r"'[^']*'", "''", sql)
