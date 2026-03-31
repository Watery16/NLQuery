# NLQuery

NLQuery is a course hackathon project that loads CSV files into SQLite and lets users query the data with either raw SQL or natural language. Natural language requests are translated to SQL by an LLM, then validated before execution.

## Architecture

The system is intentionally modular:

- `CLI`: handles user interaction only
- `CSVIngestor`: loads CSV files and inserts rows manually into SQLite
- `SchemaManager`: infers, reads, and compares table schemas
- `LLMAdapter`: converts natural language into SQL
- `SQLValidator`: blocks unsafe or invalid SQL
- `QueryService`: orchestrates validation and execution
- `SQLite`: stores ingested data and query results

Main query flow:

`CLI -> QueryService -> LLMAdapter -> SQLValidator -> SQLite`

CSV ingestion flow:

`CLI -> CSVIngestor -> SchemaManager -> SQLite`

## Features

- CSV ingestion with manual row insertion
- Schema inference for `TEXT`, `INTEGER`, and `REAL`
- Schema conflict handling with `append`, `rename`, `overwrite`, and `skip`
- SQL validation that only allows safe `SELECT` queries
- Mock-based tests for the LLM adapter
- Error logging to `error_log.txt`

## Setup

Create and activate the virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Set your OpenAI key in `.env`:

```env
OPENAI_API_KEY=your_key_here
```

## Run The CLI

```bash
python -m src.cli
```

## Run The GUI

```bash
pip install -r requirements.txt
streamlit run src/app.py
```

The GUI adds:

- CSV upload
- raw SQL execution
- natural language queries
- loaded table list in the sidebar

Supported commands:

- `load path/to/file.csv`
- `tables`
- `sql SELECT * FROM users`
- natural language questions like `show all users older than 25`
- `exit`

## Run Tests

```bash
python -m pytest tests -v
```

## Testing Strategy

- `test_schema_manager.py`: schema inference, schema reads, prompt formatting, compatibility checks
- `test_csv_ingestor.py`: create, append, rename, overwrite, skip, metadata recording
- `test_sql_validator.py`: safe `SELECT` behavior, unknown tables/columns, join validation, injection rejection
- `test_llm_adapter.py`: prompt construction, markdown stripping, API error handling
- `test_query_service.py`: orchestration, validator blocking, raw SQL path, LLM error handling

## Design Notes

- The CLI never accesses the database directly.
- LLM output is always treated as untrusted input.
- The validator defines safe behavior; the LLM does not.
- The project supports a two-step development path:
  raw SQL first, then natural language through the LLM adapter.
