from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.app_factory import build_services, default_db_path, default_error_log_path
from src.models import ConflictResolution


@st.cache_resource
def get_services(db_path: str, error_log_path: str):
    return build_services(db_path=db_path, error_log_path=error_log_path)


def save_uploaded_file(uploaded_file) -> str:
    target = Path(tempfile.gettempdir()) / uploaded_file.name
    target.write_bytes(uploaded_file.getvalue())
    return str(target)


def render_query_result(result) -> None:
    if result.sql_executed:
        st.code(result.sql_executed, language="sql")

    if result.error:
        st.error(result.error)
        return

    if result.columns:
        st.dataframe(
            pd.DataFrame(result.rows, columns=result.columns),
            use_container_width=True,
        )
    else:
        st.info("Query succeeded, but there were no rows to display.")


def main() -> None:
    st.set_page_config(page_title="NLQuery", page_icon=":bar_chart:", layout="wide")
    st.title("NLQuery")
    st.caption("Query CSV-backed SQLite data with raw SQL or natural language.")

    db_path = st.sidebar.text_input("Database path", value=default_db_path())
    error_log_path = st.sidebar.text_input(
        "Error log path",
        value=default_error_log_path(),
    )
    services = get_services(db_path=db_path, error_log_path=error_log_path)

    ingestor = services["ingestor"]
    query_service = services["query_service"]

    with st.sidebar:
        st.subheader("Loaded Tables")
        tables = query_service.list_tables()
        if tables:
            for table in tables:
                st.write(f"- {table}")
        else:
            st.write("No tables loaded yet.")

    ingest_tab, raw_sql_tab, nl_tab = st.tabs(
        ["Upload CSV", "Run SQL", "Natural Language"]
    )

    with ingest_tab:
        st.subheader("Upload CSV")
        uploaded_file = st.file_uploader("Choose a CSV file", type=["csv"])
        conflict_mode = st.selectbox(
            "On schema conflict",
            options=["skip", "rename", "overwrite"],
            index=0,
        )
        if st.button("Load CSV", type="primary", disabled=uploaded_file is None):
            try:
                saved_path = save_uploaded_file(uploaded_file)
                result = ingestor.ingest(
                    saved_path,
                    on_conflict=_map_conflict(conflict_mode),
                )
                st.success(
                    f"Loaded {result.rows_inserted} rows into '{result.table_name}' ({result.action})"
                )
                if result.message:
                    st.info(result.message)
                get_services.clear()
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    with raw_sql_tab:
        st.subheader("Run Raw SQL")
        raw_sql = st.text_area(
            "Enter a SELECT query",
            value="SELECT * FROM sales;",
            height=140,
        )
        if st.button("Run SQL"):
            render_query_result(query_service.query_raw(raw_sql))

    with nl_tab:
        st.subheader("Ask In Natural Language")
        st.write("This path requires `OPENAI_API_KEY` in your `.env` file.")
        user_query = st.text_area(
            "Ask a question about your data",
            value="Show total revenue by product",
            height=120,
        )
        if st.button("Ask NLQuery"):
            render_query_result(query_service.query(user_query))


def _map_conflict(choice: str) -> ConflictResolution:
    mapping = {
        "skip": ConflictResolution.SKIP,
        "rename": ConflictResolution.RENAME,
        "overwrite": ConflictResolution.OVERWRITE,
    }
    return mapping[choice]


if __name__ == "__main__":
    main()
