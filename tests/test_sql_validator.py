import pytest

from src.models import ColumnSchema, TableSchema
from src.sql_validator import SQLValidator


@pytest.fixture
def schema():
    return {
        "users": TableSchema(
            "users",
            [
                ColumnSchema("id", "INTEGER"),
                ColumnSchema("name", "TEXT"),
                ColumnSchema("age", "INTEGER"),
            ],
        ),
        "orders": TableSchema(
            "orders",
            [
                ColumnSchema("id", "INTEGER"),
                ColumnSchema("user_id", "INTEGER"),
                ColumnSchema("amount", "REAL"),
            ],
        ),
    }


@pytest.fixture
def validator(schema):
    return SQLValidator(schema)


def test_accepts_select_star(validator):
    assert validator.validate("SELECT * FROM users").is_valid


def test_accepts_select_with_where(validator):
    assert validator.validate("SELECT name FROM users WHERE age > 18").is_valid


def test_accepts_trailing_semicolon(validator):
    assert validator.validate("SELECT * FROM users;").is_valid


def test_accepts_select_with_join(validator):
    sql = "SELECT users.name, orders.amount FROM users JOIN orders ON users.id = orders.user_id"
    assert validator.validate(sql).is_valid


def test_rejects_insert(validator):
    assert not validator.validate("INSERT INTO users VALUES (1, 'x', 20)").is_valid


def test_rejects_drop(validator):
    assert not validator.validate("DROP TABLE users").is_valid


def test_rejects_unknown_table(validator):
    result = validator.validate("SELECT * FROM missing")
    assert not result.is_valid
    assert "missing" in result.error


def test_rejects_unknown_join_table(validator):
    result = validator.validate(
        "SELECT * FROM users JOIN hacked ON users.id = hacked.id"
    )
    assert not result.is_valid
    assert "hacked" in result.error


def test_rejects_unknown_column(validator):
    result = validator.validate("SELECT password FROM users")
    assert not result.is_valid
    assert "password" in result.error


def test_rejects_unknown_qualified_column(validator):
    result = validator.validate("SELECT users.password FROM users")
    assert not result.is_valid
    assert "users.password" in result.error


def test_rejects_comment_injection(validator):
    assert not validator.validate("SELECT * FROM users -- drop").is_valid


def test_rejects_semicolon_stacking(validator):
    assert not validator.validate("SELECT * FROM users; DROP TABLE users").is_valid


def test_accepts_aggregate(validator):
    assert validator.validate("SELECT SUM(amount) FROM orders").is_valid


def test_accepts_aggregate_with_alias(validator):
    sql = "SELECT user_id, SUM(amount) AS total_amount FROM orders GROUP BY user_id"
    result = validator.validate(sql)
    assert result.is_valid
