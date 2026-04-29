from datetime import datetime, timezone
import json

from app.database import get_connection
from app.models.fetch_run import FetchRun


SOURCE_TYPES = {"keyword", "account"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _to_fetch_run(row) -> FetchRun:
    return FetchRun(
        id=row["id"],
        source_type=row["source_type"],
        source_id=row["source_id"],
        source_label=row["source_label"],
        provider=row["provider"],
        status=row["status"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        total_found=row["total_found"],
        total_inserted=row["total_inserted"],
        total_updated=row["total_updated"],
        error_message=row["error_message"],
        debug_info=row["debug_info"],
    )


def _serialize_debug_info(debug_info) -> str:
    if not debug_info:
        return ""
    if isinstance(debug_info, str):
        return debug_info
    return json.dumps(debug_info, ensure_ascii=False, indent=2)


def create_fetch_run(
    source_type: str,
    source_id: int,
    source_label: str,
    provider: str,
    status: str = "running",
    debug_info=None,
) -> FetchRun:
    if source_type not in SOURCE_TYPES:
        raise ValueError("source_type must be 'keyword' or 'account'")

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO fetch_runs (
                source_type, source_id, source_label, provider, status, started_at, debug_info
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source_type,
                source_id,
                source_label.strip(),
                provider.strip(),
                status,
                _now(),
                _serialize_debug_info(debug_info),
            ),
        )
        fetch_run_id = cursor.lastrowid

    fetch_run = get_fetch_run(fetch_run_id)
    if fetch_run is None:
        raise RuntimeError("Fetch run was not created")
    return fetch_run


def get_fetch_run(fetch_run_id: int) -> FetchRun | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM fetch_runs
            WHERE id = ?
            """,
            (fetch_run_id,),
        ).fetchone()
    return _to_fetch_run(row) if row else None


def update_fetch_run(
    fetch_run_id: int,
    status: str,
    total_found: int = 0,
    total_inserted: int = 0,
    total_updated: int = 0,
    error_message: str = "",
    finished: bool = True,
    debug_info=None,
) -> FetchRun | None:
    finished_at = _now() if finished else None
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE fetch_runs
            SET status = ?, finished_at = ?, total_found = ?,
                total_inserted = ?, total_updated = ?, error_message = ?, debug_info = ?
            WHERE id = ?
            """,
            (
                status,
                finished_at,
                total_found,
                total_inserted,
                total_updated,
                error_message.strip(),
                _serialize_debug_info(debug_info),
                fetch_run_id,
            ),
        )
    return get_fetch_run(fetch_run_id)


def list_fetch_runs(limit: int | None = None) -> list[FetchRun]:
    sql = """
        SELECT *
        FROM fetch_runs
        ORDER BY started_at DESC, id DESC
        """
    params: tuple[int, ...] = ()
    if limit is not None:
        sql += " LIMIT ?"
        params = (limit,)

    with get_connection() as connection:
        rows = connection.execute(sql, params).fetchall()
    return [_to_fetch_run(row) for row in rows]


def list_fetch_runs_for_source(
    source_type: str,
    source_id: int,
    limit: int = 10,
) -> list[FetchRun]:
    if source_type not in SOURCE_TYPES:
        raise ValueError("source_type must be 'keyword' or 'account'")

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM fetch_runs
            WHERE source_type = ? AND source_id = ?
            ORDER BY started_at DESC, id DESC
            LIMIT ?
            """,
            (source_type, source_id, limit),
        ).fetchall()
    return [_to_fetch_run(row) for row in rows]
