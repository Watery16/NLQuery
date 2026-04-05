from unittest.mock import MagicMock

import openai
import pytest

from src.llm_adapter import LLMAdapter, LLMError
from src.models import ColumnSchema, TableSchema


@pytest.fixture
def schema():
    return {
        "users": TableSchema(
            "users",
            [
                ColumnSchema("id", "INTEGER"),
                ColumnSchema("name", "TEXT"),
            ],
        )
    }


def make_adapter(mock_client):
    adapter = LLMAdapter.__new__(LLMAdapter)
    adapter.client = mock_client
    adapter.model = "deepseek-chat"
    adapter.base_url = "https://api.deepseek.com"
    adapter.max_tokens = 300
    adapter.temperature = 0.0
    return adapter


def mock_response(content: str):
    return MagicMock(
        choices=[MagicMock(message=MagicMock(content=content))]
    )


def test_returns_clean_sql(schema):
    client = MagicMock()
    client.chat.completions.create.return_value = mock_response("SELECT * FROM users")
    adapter = make_adapter(client)

    assert adapter.translate("show all users", schema) == "SELECT * FROM users"


def test_strips_sql_markdown(schema):
    client = MagicMock()
    client.chat.completions.create.return_value = mock_response(
        "```sql\nSELECT * FROM users\n```"
    )
    adapter = make_adapter(client)

    assert adapter.translate("show all users", schema) == "SELECT * FROM users"


def test_prompt_contains_schema(schema):
    client = MagicMock()
    client.chat.completions.create.return_value = mock_response("SELECT 1")
    adapter = make_adapter(client)
    adapter.translate("how many users", schema)

    messages = client.chat.completions.create.call_args.kwargs["messages"]
    assert "users" in messages[0]["content"]
    assert "name" in messages[0]["content"]
    assert "how many users" in messages[1]["content"]


def test_raises_llm_error_on_api_failure(schema):
    client = MagicMock()
    client.chat.completions.create.side_effect = openai.OpenAIError("quota")
    adapter = make_adapter(client)

    with pytest.raises(LLMError):
        adapter.translate("anything", schema)
