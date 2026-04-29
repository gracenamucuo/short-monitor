import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from app.config import settings


KEYWORD_RULE_COLUMNS = {
    "recent_days": "INTEGER",
    "min_views": "INTEGER",
    "min_like_rate": "REAL",
    "min_comment_rate": "REAL",
    "shorts_only": "INTEGER",
    "short_confidence_threshold": "TEXT",
    "max_results": "INTEGER",
}

ACCOUNT_RULE_COLUMNS = KEYWORD_RULE_COLUMNS


def ensure_column(connection: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    columns = {row["name"] for row in rows}
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def ensure_columns(
    connection: sqlite3.Connection,
    table: str,
    columns: dict[str, str],
) -> None:
    for column, definition in columns.items():
        ensure_column(connection, table, column, definition)


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(settings.database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON;")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_database() -> None:
    db_path = settings.database_path
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with get_connection() as connection:
        connection.execute("PRAGMA journal_mode=WAL;")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS app_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            INSERT OR IGNORE INTO app_metadata (key, value)
            VALUES ('schema_version', '0')
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS keywords (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                topic TEXT NOT NULL DEFAULT '',
                enabled INTEGER NOT NULL DEFAULT 1,
                notes TEXT NOT NULL DEFAULT '',
                recent_days INTEGER,
                min_views INTEGER,
                min_like_rate REAL,
                min_comment_rate REAL,
                shorts_only INTEGER,
                short_confidence_threshold TEXT,
                max_results INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        ensure_columns(connection, "keywords", KEYWORD_RULE_COLUMNS)
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_keywords_enabled
            ON keywords (enabled)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_keywords_topic
            ON keywords (topic)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS benchmark_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id TEXT,
                handle TEXT,
                title TEXT NOT NULL,
                url TEXT NOT NULL DEFAULT '',
                topic TEXT NOT NULL DEFAULT '',
                enabled INTEGER NOT NULL DEFAULT 1,
                notes TEXT NOT NULL DEFAULT '',
                recent_days INTEGER,
                min_views INTEGER,
                min_like_rate REAL,
                min_comment_rate REAL,
                shorts_only INTEGER,
                short_confidence_threshold TEXT,
                max_results INTEGER,
                last_fetched_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        ensure_columns(connection, "benchmark_accounts", ACCOUNT_RULE_COLUMNS)
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_benchmark_accounts_enabled
            ON benchmark_accounts (enabled)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_benchmark_accounts_topic
            ON benchmark_accounts (topic)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_benchmark_accounts_channel_id
            ON benchmark_accounts (channel_id)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                youtube_video_id TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                url TEXT NOT NULL DEFAULT '',
                shorts_url TEXT NOT NULL DEFAULT '',
                thumbnail_url TEXT NOT NULL DEFAULT '',
                channel_id TEXT NOT NULL DEFAULT '',
                channel_title TEXT NOT NULL DEFAULT '',
                published_at TEXT,
                duration_seconds INTEGER,
                is_short INTEGER NOT NULL DEFAULT 1,
                view_count INTEGER NOT NULL DEFAULT 0,
                like_count INTEGER NOT NULL DEFAULT 0,
                comment_count INTEGER NOT NULL DEFAULT 0,
                hot_score REAL NOT NULL DEFAULT 0,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                raw_data TEXT NOT NULL DEFAULT ''
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_videos_published_at
            ON videos (published_at)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_videos_view_count
            ON videos (view_count)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_videos_hot_score
            ON videos (hot_score)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS fetch_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_type TEXT NOT NULL CHECK (source_type IN ('keyword', 'account')),
                source_id INTEGER NOT NULL,
                source_label TEXT NOT NULL DEFAULT '',
                provider TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                started_at TEXT NOT NULL,
                finished_at TEXT,
                total_found INTEGER NOT NULL DEFAULT 0,
                total_inserted INTEGER NOT NULL DEFAULT 0,
                total_updated INTEGER NOT NULL DEFAULT 0,
                error_message TEXT NOT NULL DEFAULT '',
                debug_info TEXT NOT NULL DEFAULT ''
            )
            """
        )
        ensure_column(connection, "fetch_runs", "debug_info", "TEXT NOT NULL DEFAULT ''")
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_fetch_runs_source
            ON fetch_runs (source_type, source_id)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_fetch_runs_started_at
            ON fetch_runs (started_at)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS video_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id INTEGER NOT NULL,
                source_type TEXT NOT NULL CHECK (source_type IN ('keyword', 'account')),
                source_id INTEGER NOT NULL,
                source_label TEXT NOT NULL DEFAULT '',
                fetch_run_id INTEGER,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE,
                FOREIGN KEY (fetch_run_id) REFERENCES fetch_runs (id) ON DELETE SET NULL,
                UNIQUE (video_id, source_type, source_id)
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_video_sources_source
            ON video_sources (source_type, source_id)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS user_video_states (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id INTEGER NOT NULL UNIQUE,
                is_favorite INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'new',
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE
            )
            """
        )
