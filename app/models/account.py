from dataclasses import dataclass


@dataclass(frozen=True)
class BenchmarkAccount:
    id: int
    channel_id: str | None
    handle: str | None
    title: str
    url: str
    topic: str
    enabled: bool
    notes: str
    recent_days: int | None
    min_views: int | None
    min_like_rate: float | None
    min_comment_rate: float | None
    shorts_only: bool | None
    short_confidence_threshold: str | None
    max_results: int | None
    last_fetched_at: str | None
    created_at: str
    updated_at: str
