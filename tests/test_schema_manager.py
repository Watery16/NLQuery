import sqlite3
import pandas as pd
import pytest
from src.db import init_db
from src.schema_manager import SchemaManager
from src.models import ColumnSchema, TableSchema


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    init_db(c)
    return c


@pytest.fixture
def sm(conn):
    return SchemaManager(conn)


# ── infer_from_dataframe ──────────────────────────────────

def test_infer_text_column(sm):
    df = pd.DataFrame({"name": ["Alice"]})
    schema = sm.infer_from_dataframe(df, "users")
    assert schema.columns[0] == ColumnSchema("name", "TEXT")


def test_infer_integer_column(sm):
    df = pd.DataFrame({"age": [30]})
    schema = sm.infer_from_dataframe(df, "users")
    assert schema.columns[0].dtype == "INTEGER"


def test_infer_real_column(sm):
    df = pd.DataFrame({"score": [9.5]})
    schema = sm.infer_from_dataframe(df, "users")
    assert schema.columns[0].dtype == "REAL"


def test_infer_normalizes_column_names(sm):
    df = pd.DataFrame({"  Name ": ["Alice"], "AGE": [30]})
    schema = sm.infer_from_dataframe(df, "users")
    names = [c.name for c in schema.columns]
    assert "name" in names and "age" in names


def test_infer_no_id_column(sm):
    df = pd.DataFrame({"name": ["Alice"]})
    schema = sm.infer_from_dataframe(df, "users")
    assert all(c.name != "id" for c in schema.columns)


# ── create_table ─────────────────────────────────────────

def test_create_table_adds_id(sm, conn):
    schema = TableSchema("users", [ColumnSchema("name", "TEXT")])
    sm.create_table(schema)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(users)")]
    assert cols[0] == "id"


def test_create_table_is_idempotent(sm):
    schema = TableSchema("users", [ColumnSchema("name", "TEXT")])
    sm.create_table(schema)
    sm.create_table(schema)  # 第二次不应该报错


# ── get_schema ────────────────────────────────────────────

def test_get_schema_returns_none_for_missing(sm):
    assert sm.get_schema("nonexistent") is None


def test_get_schema_round_trip(sm):
    schema = TableSchema("users", [
        ColumnSchema("name", "TEXT"),
        ColumnSchema("age", "INTEGER"),
    ])
    sm.create_table(schema)
    result = sm.get_schema("users")
    col_names = [c.name for c in result.columns]
    assert "name" in col_names and "age" in col_names


# ── get_all_schemas ───────────────────────────────────────

def test_get_all_schemas_returns_all_tables(sm):
    sm.create_table(TableSchema("users",  [ColumnSchema("name", "TEXT")]))
    sm.create_table(TableSchema("orders", [ColumnSchema("amount", "REAL")]))
    schemas = sm.get_all_schemas()
    assert "users" in schemas
    assert "orders" in schemas


def test_get_all_schemas_excludes_metadata_tables(sm):
    schemas = sm.get_all_schemas()
    # 元数据表不应该出现在业务 schema 里
    assert "ingested_files" not in schemas
    assert "table_registry" not in schemas


# ── match ─────────────────────────────────────────────────

def test_match_compatible(sm):
    df = pd.DataFrame({"name": ["a"], "age": [1]})
    inferred = sm.infer_from_dataframe(df, "users")
    sm.create_table(inferred)
    existing = sm.get_schema("users")
    assert sm.match(inferred, existing) is True


def test_match_different_columns(sm):
    df1 = pd.DataFrame({"name": ["a"]})
    df2 = pd.DataFrame({"email": ["a@b.com"]})
    assert sm.match(
        sm.infer_from_dataframe(df1, "t"),
        sm.infer_from_dataframe(df2, "t")
    ) is False


def test_match_ignores_id_column(sm):
    df = pd.DataFrame({"name": ["Alice"], "age": [30]})
    inferred = sm.infer_from_dataframe(df, "users")
    sm.create_table(inferred)
    existing = sm.get_schema("users")  # 读回来包含 id 列
    assert sm.match(inferred, existing) is True  # 仍然应该兼容


# ── format_for_prompt ─────────────────────────────────────

def test_format_for_prompt_contains_table_name(sm):
    sm.create_table(TableSchema("users", [ColumnSchema("name", "TEXT")]))
    schemas = sm.get_all_schemas()
    output = sm.format_for_prompt(schemas)
    assert "users" in output


def test_format_for_prompt_contains_column_info(sm):
    sm.create_table(TableSchema("users", [
        ColumnSchema("name", "TEXT"),
        ColumnSchema("age",  "INTEGER"),
    ]))
    schemas = sm.get_all_schemas()
    output = sm.format_for_prompt(schemas)
    assert "name" in output
    assert "age" in output