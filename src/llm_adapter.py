from __future__ import annotations

from openai import OpenAI, OpenAIError

from src.models import TableSchema


class LLMError(Exception):
    pass


class LLMAdapter:
    def __init__(
        self,
        api_key: str,
        model: str = "deepseek-chat",
        base_url: str = "https://api.deepseek.com",
        max_tokens: int = 300,
        temperature: float = 0.0,
    ):
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.base_url = base_url
        self.max_tokens = max_tokens
        self.temperature = temperature

    def translate(self, user_query: str, schema: dict[str, TableSchema]) -> str:
        messages = self._build_prompt(user_query, schema)
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )
        except OpenAIError as exc:
            raise LLMError(f"API call failed: {exc}") from exc

        content = response.choices[0].message.content or ""
        return self._strip_markdown(content).strip()

    def _build_prompt(
        self,
        user_query: str,
        schema: dict[str, TableSchema],
    ) -> list[dict[str, str]]:
        schema_text = self._format_schema(schema)
        return [
            {
                "role": "system",
                "content": (
                    "You are a SQL generator for SQLite databases.\n"
                    "Return only a valid SQLite SELECT statement.\n"
                    "Do not include markdown, explanation, or comments.\n"
                    "Use only the provided tables and columns.\n\n"
                    f"Database schema:\n{schema_text}"
                ),
            },
            {
                "role": "user",
                "content": user_query,
            },
        ]

    def _format_schema(self, schema: dict[str, TableSchema]) -> str:
        if not schema:
            return "(no tables available)"
        lines = []
        for table_name in sorted(schema):
            table = schema[table_name]
            columns = ", ".join(f"{column.name} {column.dtype}" for column in table.columns)
            lines.append(f"- {table.name} ({columns})")
        return "\n".join(lines)

    def _strip_markdown(self, text: str) -> str:
        stripped = text.strip()
        if stripped.startswith("```") and stripped.endswith("```"):
            lines = stripped.splitlines()
            return "\n".join(lines[1:-1]).strip()
        if stripped.startswith("`") and stripped.endswith("`"):
            return stripped[1:-1].strip()
        return stripped
