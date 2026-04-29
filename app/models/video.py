from dataclasses import dataclass


@dataclass(frozen=True)
class Video:
    id: int
    youtube_video_id: str
    title: str
    url: str
    shorts_url: str
    thumbnail_url: str
    channel_id: str
    channel_title: str
    published_at: str | None
    duration_seconds: int | None
    is_short: bool
    view_count: int
    like_count: int
    comment_count: int
    hot_score: float
    first_seen_at: str
    last_seen_at: str
    raw_data: str


@dataclass(frozen=True)
class VideoSource:
    id: int
    video_id: int
    source_type: str
    source_id: int
    source_label: str
    fetch_run_id: int | None
    first_seen_at: str
    last_seen_at: str


@dataclass(frozen=True)
class UserVideoState:
    id: int
    video_id: int
    is_favorite: bool
    status: str
    note: str
    created_at: str
    updated_at: str
