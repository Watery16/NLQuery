from dataclasses import dataclass, field
from enum import Enum


@dataclass
class ColumnSchema:
    name: str
    dtype: str  # "TEXT" | "INTEGER" | "REAL"


@dataclass
class TableSchema:
    name: str
    columns: list[ColumnSchema] = field(default_factory=list)


@dataclass
class IngestResult:
    table_name: str
    rows_inserted: int
    action: str        # "created" | "appended" | "skipped"
    message: str = ""


@dataclass
class ValidationResult:
    is_valid: bool
    error: str | None = None


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    sql_executed: str
    error: str | None = None


class ConflictResolution(Enum):
    APPEND    = "append"
    RENAME    = "rename"
    OVERWRITE = "overwrite"
    SKIP      = "skip"