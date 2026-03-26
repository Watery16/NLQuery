import sqlite3


def init_db(conn: sqlite3.Connection) -> None:
    """创建所有元数据表，幂等操作，每次启动都可以安全调用"""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS ingested_files (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            filename      TEXT    NOT NULL,
            table_name    TEXT    NOT NULL,
            action        TEXT    NOT NULL,
            rows_inserted INTEGER NOT NULL,
            ingested_at   TEXT    NOT NULL
        );
        CREATE TABLE IF NOT EXISTS table_registry (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            table_name  TEXT    NOT NULL UNIQUE,
            created_at  TEXT    NOT NULL,
            row_count   INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS column_registry (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            table_id INTEGER NOT NULL REFERENCES table_registry(id),
            col_name TEXT    NOT NULL,
            dtype    TEXT    NOT NULL,
            position INTEGER NOT NULL
        );
    """)
    conn.commit()


def get_connection(db_path: str = "app.db") -> sqlite3.Connection:
    return sqlite3.connect(db_path)