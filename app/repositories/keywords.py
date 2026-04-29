from datetime import datetime, timezone

from app.database import get_connection
from app.models.keyword import Keyword


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _to_keyword(row) -> Keyword:
    return Keyword(
        id=row["id"],
        name=row["name"],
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
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def list_keywords() -> list[Keyword]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                id, name, topic, enabled, notes,
                recent_days, min_views, min_like_rate, min_comment_rate,
                shorts_only, short_confidence_threshold, max_results,
                created_at, updated_at
            FROM keywords
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()
    return [_to_keyword(row) for row in rows]


def list_enabled_keywords() -> list[Keyword]:
    return [keyword for keyword in list_keywords() if keyword.enabled]


def get_keyword(keyword_id: int) -> Keyword | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                id, name, topic, enabled, notes,
                recent_days, min_views, min_like_rate, min_comment_rate,
                shorts_only, short_confidence_threshold, max_results,
                created_at, updated_at
            FROM keywords
            WHERE id = ?
            """,
            (keyword_id,),
        ).fetchone()
    return _to_keyword(row) if row else None


def create_keyword(
    name: str,
    topic: str = "",
    notes: str = "",
    recent_days: int | None = None,
    min_views: int | None = None,
    min_like_rate: float | None = None,
    min_comment_rate: float | None = None,
    shorts_only: bool | None = None,
    short_confidence_threshold: str | None = None,
    max_results: int | None = None,
) -> Keyword:
    timestamp = _now()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO keywords (
                name, topic, enabled, notes,
                recent_days, min_views, min_like_rate, min_comment_rate,
                shorts_only, short_confidence_threshold, max_results,
                created_at, updated_at
            )
            VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name.strip(),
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
        keyword_id = cursor.lastrowid

    keyword = get_keyword(keyword_id)
    if keyword is None:
        raise RuntimeError("Keyword was not created")
    return keyword


def update_keyword(
    keyword_id: int,
    name: str,
    topic: str = "",
    notes: str = "",
    recent_days: int | None = None,
    min_views: int | None = None,
    min_like_rate: float | None = None,
    min_comment_rate: float | None = None,
    shorts_only: bool | None = None,
    short_confidence_threshold: str | None = None,
    max_results: int | None = None,
) -> Keyword | None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE keywords
            SET name = ?, topic = ?, notes = ?,
                recent_days = ?, min_views = ?, min_like_rate = ?, min_comment_rate = ?,
                shorts_only = ?, short_confidence_threshold = ?, max_results = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                name.strip(),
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
                keyword_id,
            ),
        )
    return get_keyword(keyword_id)


def set_keyword_enabled(keyword_id: int, enabled: bool) -> Keyword | None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE keywords
            SET enabled = ?, updated_at = ?
            WHERE id = ?
            """,
            (1 if enabled else 0, _now(), keyword_id),
        )
    return get_keyword(keyword_id)


def delete_keyword(keyword_id: int) -> None:
    with get_connection() as connection:
        connection.execute("DELETE FROM keywords WHERE id = ?", (keyword_id,))
