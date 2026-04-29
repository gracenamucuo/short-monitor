from datetime import datetime, timezone

from app.database import get_connection
from app.models.account import BenchmarkAccount


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _to_account(row) -> BenchmarkAccount:
    return BenchmarkAccount(
        id=row["id"],
        channel_id=row["channel_id"],
        handle=row["handle"],
        title=row["title"],
        url=row["url"],
        topic=row["topic"],
        enabled=bool(row["enabled"]),
        notes=row["notes"],
        recent_days=row["recent_days"],
        min_views=row["min_views"],
        min_like_rate=row["min_like_rate"],
        min_comment_rate=row["min_comment_rate"],
        shorts_only=bool(row["shorts_only"]) if row["shorts_only"] is not None else None,
        short_confidence_threshold=row["short_confidence_threshold"],
        max_results=row["max_results"],
        last_fetched_at=row["last_fetched_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def list_accounts() -> list[BenchmarkAccount]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                id, channel_id, handle, title, url, topic, enabled, notes,
                recent_days, min_views, min_like_rate, min_comment_rate,
                shorts_only, short_confidence_threshold, max_results,
                last_fetched_at, created_at, updated_at
            FROM benchmark_accounts
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()
    return [_to_account(row) for row in rows]


def list_enabled_accounts() -> list[BenchmarkAccount]:
    return [account for account in list_accounts() if account.enabled]


def get_account(account_id: int) -> BenchmarkAccount | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                id, channel_id, handle, title, url, topic, enabled, notes,
                recent_days, min_views, min_like_rate, min_comment_rate,
                shorts_only, short_confidence_threshold, max_results,
                last_fetched_at, created_at, updated_at
            FROM benchmark_accounts
            WHERE id = ?
            """,
            (account_id,),
        ).fetchone()
    return _to_account(row) if row else None


def create_account(
    title: str,
    url: str = "",
    topic: str = "",
    notes: str = "",
    channel_id: str = "",
    handle: str = "",
    recent_days: int | None = None,
    min_views: int | None = None,
    min_like_rate: float | None = None,
    min_comment_rate: float | None = None,
    shorts_only: bool | None = None,
    short_confidence_threshold: str | None = None,
    max_results: int | None = None,
) -> BenchmarkAccount:
    timestamp = _now()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO benchmark_accounts (
                channel_id, handle, title, url, topic, enabled, notes,
                recent_days, min_views, min_like_rate, min_comment_rate,
                shorts_only, short_confidence_threshold, max_results,
                last_fetched_at, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)
            """,
            (
                channel_id.strip() or None,
                handle.strip() or None,
                title.strip(),
                url.strip(),
                topic.strip(),
                notes.strip(),
                recent_days,
                min_views,
                min_like_rate,
                min_comment_rate,
                1 if shorts_only is True else 0 if shorts_only is False else None,
                short_confidence_threshold,
                max_results,
                timestamp,
                timestamp,
            ),
        )
        account_id = cursor.lastrowid

    account = get_account(account_id)
    if account is None:
        raise RuntimeError("Benchmark account was not created")
    return account


def update_account(
    account_id: int,
    title: str,
    url: str = "",
    topic: str = "",
    notes: str = "",
    channel_id: str = "",
    handle: str = "",
    recent_days: int | None = None,
    min_views: int | None = None,
    min_like_rate: float | None = None,
    min_comment_rate: float | None = None,
    shorts_only: bool | None = None,
    short_confidence_threshold: str | None = None,
    max_results: int | None = None,
) -> BenchmarkAccount | None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE benchmark_accounts
            SET channel_id = ?, handle = ?, title = ?, url = ?, topic = ?, notes = ?,
                recent_days = ?, min_views = ?, min_like_rate = ?, min_comment_rate = ?,
                shorts_only = ?, short_confidence_threshold = ?, max_results = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                channel_id.strip() or None,
                handle.strip() or None,
                title.strip(),
                url.strip(),
                topic.strip(),
                notes.strip(),
                recent_days,
                min_views,
                min_like_rate,
                min_comment_rate,
                1 if shorts_only is True else 0 if shorts_only is False else None,
                short_confidence_threshold,
                max_results,
                _now(),
                account_id,
            ),
        )
    return get_account(account_id)


def set_account_enabled(account_id: int, enabled: bool) -> BenchmarkAccount | None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE benchmark_accounts
            SET enabled = ?, updated_at = ?
            WHERE id = ?
            """,
            (1 if enabled else 0, _now(), account_id),
        )
    return get_account(account_id)


def delete_account(account_id: int) -> None:
    with get_connection() as connection:
        connection.execute("DELETE FROM benchmark_accounts WHERE id = ?", (account_id,))
