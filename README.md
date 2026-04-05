# NLQuery

This is my EC530 hackathon project.

The main idea of this project is simple:

- load CSV data into SQLite
- let the user query the data
- check the SQL before running it

The user can query the data in two ways:

- write SQL directly
- ask a question in natural language

## What This Project Does

- reads CSV files
- creates tables in SQLite
- checks whether a table already exists
- handles schema conflicts
- runs safe SQL queries
- supports natural language questions

## Main Files

- `src/cli.py`
  The command line interface.

- `src/app.py`
  The Streamlit GUI.

- `src/csv_ingestor.py`
  Reads CSV files and inserts the data into SQLite.

- `src/schema_manager.py`
  Infers schema and compares table structure.

- `src/query_service.py`
  Connects the query steps together.

- `src/sql_validator.py`
  Checks whether SQL is valid and safe.

- `src/llm_adapter.py`
  Turns a natural language question into candidate SQL.

- `src/db.py`
  Creates the database connection and metadata tables.

## Project Structure

```text
nlquery/
├── src/
├── tests/
├── .github/workflows/
├── requirements.txt
└── README.md
```

## Setup

Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

If you want to use natural language queries, create a `.env` file and add:

```env
DEEPSEEK_API_KEY=your_key_here
```

This project uses DeepSeek as the default provider for natural language queries.
If needed, it can still fall back to `OPENAI_API_KEY`.

## Run The CLI

```bash
python -m src.cli
```

You can use commands like:

- `load path/to/file.csv`
- `tables`
- `sql SELECT * FROM users`
- a natural language question
- `exit`

## Run The GUI

```bash
streamlit run src/app.py
```

The GUI lets the user:

- upload a CSV file
- run raw SQL
- ask a question
- view loaded tables

## Example CLI Run

```bash
python -m src.cli
load tests/fixtures/sales.csv
tables
sql SELECT product, SUM(revenue) AS total_revenue FROM sales GROUP BY product;
show total revenue by product
```

## Two Main Workflows

### 1. CSV Ingestion

- user loads a CSV file
- the CSV is read with pandas
- the schema is inferred
- the system checks the existing table schema
- the system decides whether to create, append, rename, overwrite, or skip
- the rows are inserted into SQLite

### 2. Query Processing

- user enters a query
- the system gets the current schema
- the system gets SQL text
- the SQL validator checks the SQL
- if the SQL is valid, SQLite executes it
- the result is returned to the user

## SQL Validation

The SQL validator is one of the most important parts of this project.

It checks things like:

- only `SELECT` queries are allowed
- unknown tables are rejected
- unknown columns are rejected
- stacked statements are rejected
- SQL comments are rejected

This helps protect the database before a query is executed.

## Testing

I wrote tests for the main parts of the project:

- schema manager
- CSV ingestor
- SQL validator
- LLM adapter
- query service

Run the tests with:

```bash
python -m pytest tests -v
```

## Example Bug I Fixed

At one point, the validator rejected any SQL statement that ended with a semicolon.

That caused a problem because a valid query like this should be accepted:

```sql
SELECT product, SUM(revenue) AS total_revenue FROM sales GROUP BY product;
```

I changed the validator so it allows one trailing semicolon, but it still rejects unsafe multi-statement input like:

```sql
SELECT * FROM users; DROP TABLE users
```

## Limitation

The validator is still simple. It checks query structure, but it is not a full SQL parser.

That means some valid SQLite queries may still not be supported.
