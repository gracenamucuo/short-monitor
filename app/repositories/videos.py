import json
from datetime import datetime, timezone
from typing import Any

from app.database import get_connection
from app.models.video import UserVideoState, Video, VideoSource
from app.services import score_service


SOURCE_TYPES = {"keyword", "account"}
VIDEO_STATUSES = {"new", "reviewed", "ignored", "selected"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _serialize_raw_data(raw_data: Any) -> str:
    if raw_data is None:
        return ""
    if isinstance(raw_data, str):
        return raw_data
    return json.dumps(raw_data, ensure_ascii=False, separators=(",", ":"))


def _to_video(row) -> Video:
    return Video(
        id=row["id"],
        youtube_video_id=row["youtube_video_id"],
        title=row["title"],
        url=row["url"],
        shorts_url=row["shorts_url"],
        thumbnail_url=row["thumbnail_url"],
        channel_id=row["channel_id"],
        channel_title=row["channel_title"],
        published_at=row["published_at"],
        duration_seconds=row["duration_seconds"],
        is_short=bool(row["is_short"]),
        view_count=row["view_count"],
        like_count=row["like_count"],
        comment_count=row["comment_count"],
        hot_score=row["hot_score"],
        first_seen_at=row["first_seen_at"],
        last_seen_at=row["last_seen_at"],
        raw_data=row["raw_data"],
    )


def _to_video_source(row) -> VideoSource:
    return VideoSource(
        id=row["id"],
        video_id=row["video_id"],
        source_type=row["source_type"],
        source_id=row["source_id"],
        source_label=row["source_label"],
        fetch_run_id=row["fetch_run_id"],
        first_seen_at=row["first_seen_at"],
        last_seen_at=row["last_seen_at"],
    )


def _to_user_video_state(row) -> UserVideoState:
    return UserVideoState(
        id=row["id"],
        video_id=row["video_id"],
        is_favorite=bool(row["is_favorite"]),
        status=row["status"],
        note=row["note"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def get_video(video_id: int) -> Video | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM videos
            WHERE id = ?
            """,
            (video_id,),
        ).fetchone()
    return _to_video(row) if row else None


def get_video_by_youtube_id(youtube_video_id: str) -> Video | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM videos
            WHERE youtube_video_id = ?
            """,
            (youtube_video_id,),
        ).fetchone()
    return _to_video(row) if row else None


def list_videos() -> list[Video]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM videos
            ORDER BY last_seen_at DESC, id DESC
            """
        ).fetchall()
    return [_to_video(row) for row in rows]


def recalculate_all_hot_scores() -> int:
    videos = list_videos()
    with get_connection() as connection:
        for video in videos:
            connection.execute(
                """
                UPDATE videos
                SET hot_score = ?
                WHERE id = ?
                """,
                (
                    score_service.calculate_hot_score(
                        view_count=video.view_count,
                        like_count=video.like_count,
                        comment_count=video.comment_count,
                        published_at=video.published_at,
                        is_short=video.is_short,
                    ),
                    video.id,
                ),
            )
    return len(videos)


def search_videos(
    source_type: str = "",
    source_q: str = "",
    is_short: str = "",
    favorite: str = "all",
    status: str = "all",
    min_views: int | None = None,
    min_like_rate: float | None = None,
    recent_days: int | None = None,
    q: str = "",
    channel_q: str = "",
    sort: str = "recent",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict[str, Any]], int]:
    where = ["1 = 1"]
    params: list[Any] = []

    if source_type in SOURCE_TYPES or source_q.strip():
        source_filters = ["vs.video_id = v.id"]
        if source_type in SOURCE_TYPES:
            source_filters.append("vs.source_type = ?")
            params.append(source_type)
        if source_q.strip():
            source_filters.append("vs.source_label LIKE ? COLLATE NOCASE")
            params.append(f"%{source_q.strip()}%")
        where.append(
            "EXISTS (SELECT 1 FROM video_sources vs WHERE " + " AND ".join(source_filters) + ")"
        )

    if is_short == "yes":
        where.append("v.is_short = 1")
    elif is_short == "no":
        where.append("v.is_short = 0")

    if favorite == "yes":
        where.append("COALESCE(uvs.is_favorite, 0) = 1")
    elif favorite == "no":
        where.append("COALESCE(uvs.is_favorite, 0) = 0")

    if status in VIDEO_STATUSES:
        where.append("COALESCE(uvs.status, 'new') = ?")
        params.append(status)

    if min_views is not None:
        where.append("v.view_count >= ?")
        params.append(min_views)

    if min_like_rate is not None:
        where.append("v.view_count > 0")
        where.append("(v.like_count * 1.0 / v.view_count) >= ?")
        params.append(min_like_rate)

    if recent_days is not None:
        cutoff = datetime.now(timezone.utc).timestamp() - recent_days * 86400
        cutoff_iso = datetime.fromtimestamp(cutoff, tz=timezone.utc).isoformat(timespec="seconds")
        where.append("v.published_at >= ?")
        params.append(cutoff_iso)

    if q.strip():
        where.append("v.title LIKE ? COLLATE NOCASE")
        params.append(f"%{q.strip()}%")

    if channel_q.strip():
        where.append("v.channel_title LIKE ? COLLATE NOCASE")
        params.append(f"%{channel_q.strip()}%")

    order_by = {
        "recent": "v.last_seen_at DESC, v.id DESC",
        "published": "v.published_at DESC, v.id DESC",
        "views": "v.view_count DESC, v.id DESC",
        "hot_score": "v.hot_score DESC, v.view_count DESC, v.id DESC",
    }.get(sort, "v.last_seen_at DESC, v.id DESC")

    page = max(page, 1)
    page_size = max(min(page_size, 100), 1)
    offset = (page - 1) * page_size
    where_sql = " AND ".join(where)
    from_sql = "videos v LEFT JOIN user_video_states uvs ON uvs.video_id = v.id"

    with get_connection() as connection:
        total = connection.execute(
            f"SELECT COUNT(*) AS total FROM {from_sql} WHERE {where_sql}",
            params,
        ).fetchone()["total"]

        rows = connection.execute(
            f"""
            SELECT v.*
            FROM {from_sql}
            WHERE {where_sql}
            ORDER BY {order_by}
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

        videos = [_to_video(row) for row in rows]
        video_ids = [video.id for video in videos]
        sources_by_video_id: dict[int, list[VideoSource]] = {video.id: [] for video in videos}
        states_by_video_id: dict[int, UserVideoState] = {}

        if video_ids:
            placeholders = ",".join("?" for _ in video_ids)
            source_rows = connection.execute(
                f"""
                SELECT *
                FROM video_sources
                WHERE video_id IN ({placeholders})
                ORDER BY source_type ASC, source_label ASC, id ASC
                """,
                video_ids,
            ).fetchall()
            for row in source_rows:
                source = _to_video_source(row)
                sources_by_video_id.setdefault(source.video_id, []).append(source)

            state_rows = connection.execute(
                f"""
                SELECT *
                FROM user_video_states
                WHERE video_id IN ({placeholders})
                """,
                video_ids,
            ).fetchall()
            for row in state_rows:
                state = _to_user_video_state(row)
                states_by_video_id[state.video_id] = state

    items = [
        {
            "video": video,
            "sources": sources_by_video_id.get(video.id, []),
            "state": states_by_video_id.get(video.id) or ensure_user_video_state(video.id),
        }
        for video in videos
    ]
    return items, total


def list_videos_for_source(
    source_type: str,
    source_id: int,
    sort: str = "recent",
    page: int = 1,
    page_size: int = 10,
) -> tuple[list[dict[str, Any]], int]:
    if source_type not in SOURCE_TYPES:
        raise ValueError("source_type must be 'keyword' or 'account'")

    order_by = {
        "recent": "v.last_seen_at DESC, v.id DESC",
        "published": "v.published_at DESC, v.id DESC",
        "views": "v.view_count DESC, v.id DESC",
        "hot_score": "v.hot_score DESC, v.view_count DESC, v.id DESC",
    }.get(sort, "v.last_seen_at DESC, v.id DESC")

    page = max(page, 1)
    page_size = max(min(page_size, 50), 1)
    offset = (page - 1) * page_size

    with get_connection() as connection:
        total = connection.execute(
            """
            SELECT COUNT(DISTINCT v.id) AS total
            FROM videos v
            JOIN video_sources vs ON vs.video_id = v.id
            WHERE vs.source_type = ? AND vs.source_id = ?
            """,
            (source_type, source_id),
        ).fetchone()["total"]

        rows = connection.execute(
            f"""
            SELECT DISTINCT v.*
            FROM videos v
            JOIN video_sources vs ON vs.video_id = v.id
            WHERE vs.source_type = ? AND vs.source_id = ?
            ORDER BY {order_by}
            LIMIT ? OFFSET ?
            """,
            (source_type, source_id, page_size, offset),
        ).fetchall()

        videos = [_to_video(row) for row in rows]
        video_ids = [video.id for video in videos]
        sources_by_video_id: dict[int, list[VideoSource]] = {video.id: [] for video in videos}
        states_by_video_id: dict[int, UserVideoState] = {}

        if video_ids:
            placeholders = ",".join("?" for _ in video_ids)
            source_rows = connection.execute(
                f"""
                SELECT *
                FROM video_sources
                WHERE video_id IN ({placeholders})
                ORDER BY source_type ASC, source_label ASC, id ASC
                """,
                video_ids,
            ).fetchall()
            for row in source_rows:
                source = _to_video_source(row)
                sources_by_video_id.setdefault(source.video_id, []).append(source)

            state_rows = connection.execute(
                f"""
                SELECT *
                FROM user_video_states
                WHERE video_id IN ({placeholders})
                """,
                video_ids,
            ).fetchall()
            for row in state_rows:
                state = _to_user_video_state(row)
                states_by_video_id[state.video_id] = state

    items = [
        {
            "video": video,
            "sources": sources_by_video_id.get(video.id, []),
            "state": states_by_video_id.get(video.id) or ensure_user_video_state(video.id),
        }
        for video in videos
    ]
    return items, total


def count_videos_by_source(source_type: str) -> dict[int, int]:
    if source_type not in SOURCE_TYPES:
        raise ValueError("source_type must be 'keyword' or 'account'")

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT source_id, COUNT(DISTINCT video_id) AS total
            FROM video_sources
            WHERE source_type = ?
            GROUP BY source_id
            """,
            (source_type,),
        ).fetchall()
    return {row["source_id"]: row["total"] for row in rows}


def get_video_item(video_id: int) -> dict[str, Any] | None:
    video = get_video(video_id)
    if video is None:
        return None
    return {
        "video": video,
        "sources": list_video_sources(video.id),
        "state": ensure_user_video_state(video.id),
    }


def upsert_video(data: dict[str, Any]) -> tuple[Video, bool]:
    youtube_video_id = str(data.get("youtube_video_id", "")).strip()
    title = str(data.get("title", "")).strip()

    if not youtube_video_id:
        raise ValueError("youtube_video_id is required")
    if not title:
        raise ValueError("title is required")

    existing = get_video_by_youtube_id(youtube_video_id)
    timestamp = _now()
    values = {
        "youtube_video_id": youtube_video_id,
        "title": title,
        "url": str(data.get("url", "")).strip(),
        "shorts_url": str(data.get("shorts_url", "")).strip(),
        "thumbnail_url": str(data.get("thumbnail_url", "")).strip(),
        "channel_id": str(data.get("channel_id", "")).strip(),
        "channel_title": str(data.get("channel_title", "")).strip(),
        "published_at": data.get("published_at"),
        "duration_seconds": data.get("duration_seconds"),
        "is_short": 1 if data.get("is_short", True) else 0,
        "view_count": int(data.get("view_count", 0) or 0),
        "like_count": int(data.get("like_count", 0) or 0),
        "comment_count": int(data.get("comment_count", 0) or 0),
        "raw_data": _serialize_raw_data(data.get("raw_data")),
    }
    values["hot_score"] = score_service.calculate_hot_score(
        view_count=values["view_count"],
        like_count=values["like_count"],
        comment_count=values["comment_count"],
        published_at=values["published_at"],
        is_short=bool(values["is_short"]),
    )

    if existing is None:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO videos (
                    youtube_video_id, title, url, shorts_url, thumbnail_url,
                    channel_id, channel_title, published_at, duration_seconds,
                    is_short, view_count, like_count, comment_count, hot_score,
                    first_seen_at, last_seen_at, raw_data
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    values["youtube_video_id"],
                    values["title"],
                    values["url"],
                    values["shorts_url"],
                    values["thumbnail_url"],
                    values["channel_id"],
                    values["channel_title"],
                    values["published_at"],
                    values["duration_seconds"],
                    values["is_short"],
                    values["view_count"],
                    values["like_count"],
                    values["comment_count"],
                    values["hot_score"],
                    timestamp,
                    timestamp,
                    values["raw_data"],
                ),
            )
            video_id = cursor.lastrowid

        video = get_video(video_id)
        if video is None:
            raise RuntimeError("Video was not created")
        ensure_user_video_state(video.id)
        return video, True

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE videos
            SET title = ?, url = ?, shorts_url = ?, thumbnail_url = ?,
                channel_id = ?, channel_title = ?, published_at = ?,
                duration_seconds = ?, is_short = ?, view_count = ?,
                like_count = ?, comment_count = ?, hot_score = ?,
                last_seen_at = ?, raw_data = ?
            WHERE id = ?
            """,
            (
                values["title"],
                values["url"],
                values["shorts_url"],
                values["thumbnail_url"],
                values["channel_id"],
                values["channel_title"],
                values["published_at"],
                values["duration_seconds"],
                values["is_short"],
                values["view_count"],
                values["like_count"],
                values["comment_count"],
                values["hot_score"],
                timestamp,
                values["raw_data"],
                existing.id,
            ),
        )

    video = get_video(existing.id)
    if video is None:
        raise RuntimeError("Video disappeared during update")
    ensure_user_video_state(video.id)
    return video, False


def ensure_user_video_state(video_id: int) -> UserVideoState:
    timestamp = _now()
    with get_connection() as connection:
        connection.execute(
            """
            INSERT OR IGNORE INTO user_video_states (
                video_id, is_favorite, status, note, created_at, updated_at
            )
            VALUES (?, 0, 'new', '', ?, ?)
            """,
            (video_id, timestamp, timestamp),
        )
        row = connection.execute(
            """
            SELECT *
            FROM user_video_states
            WHERE video_id = ?
            """,
            (video_id,),
        ).fetchone()
    return _to_user_video_state(row)


def get_user_video_state(video_id: int) -> UserVideoState | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM user_video_states
            WHERE video_id = ?
            """,
            (video_id,),
        ).fetchone()
    return _to_user_video_state(row) if row else None


def set_favorite(video_id: int, is_favorite: bool) -> UserVideoState:
    ensure_user_video_state(video_id)
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE user_video_states
            SET is_favorite = ?, updated_at = ?
            WHERE video_id = ?
            """,
            (1 if is_favorite else 0, _now(), video_id),
        )
    state = get_user_video_state(video_id)
    if state is None:
        raise RuntimeError("User video state was not updated")
    return state


def set_status(video_id: int, status: str) -> UserVideoState:
    if status not in VIDEO_STATUSES:
        raise ValueError("Invalid video status")
    ensure_user_video_state(video_id)
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE user_video_states
            SET status = ?, updated_at = ?
            WHERE video_id = ?
            """,
            (status, _now(), video_id),
        )
    state = get_user_video_state(video_id)
    if state is None:
        raise RuntimeError("User video state was not updated")
    return state


def set_note(video_id: int, note: str) -> UserVideoState:
    ensure_user_video_state(video_id)
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE user_video_states
            SET note = ?, updated_at = ?
            WHERE video_id = ?
            """,
            (note.strip(), _now(), video_id),
        )
    state = get_user_video_state(video_id)
    if state is None:
        raise RuntimeError("User video state was not updated")
    return state


def upsert_video_source(
    video_id: int,
    source_type: str,
    source_id: int,
    source_label: str = "",
    fetch_run_id: int | None = None,
) -> VideoSource:
    if source_type not in SOURCE_TYPES:
        raise ValueError("source_type must be 'keyword' or 'account'")

    timestamp = _now()
    with get_connection() as connection:
        existing = connection.execute(
            """
            SELECT *
            FROM video_sources
            WHERE video_id = ? AND source_type = ? AND source_id = ?
            """,
            (video_id, source_type, source_id),
        ).fetchone()

        if existing is None:
            cursor = connection.execute(
                """
                INSERT INTO video_sources (
                    video_id, source_type, source_id, source_label,
                    fetch_run_id, first_seen_at, last_seen_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (video_id, source_type, source_id, source_label.strip(), fetch_run_id, timestamp, timestamp),
            )
            source_row = connection.execute(
                "SELECT * FROM video_sources WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        else:
            connection.execute(
                """
                UPDATE video_sources
                SET source_label = ?, fetch_run_id = ?, last_seen_at = ?
                WHERE id = ?
                """,
                (source_label.strip(), fetch_run_id, timestamp, existing["id"]),
            )
            source_row = connection.execute(
                "SELECT * FROM video_sources WHERE id = ?",
                (existing["id"],),
            ).fetchone()

    return _to_video_source(source_row)


def list_video_sources(video_id: int | None = None) -> list[VideoSource]:
    query = "SELECT * FROM video_sources"
    params: tuple[Any, ...] = ()
    if video_id is not None:
        query += " WHERE video_id = ?"
        params = (video_id,)
    query += " ORDER BY first_seen_at ASC, id ASC"

    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [_to_video_source(row) for row in rows]
