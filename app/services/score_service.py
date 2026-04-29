from datetime import datetime, timezone
from math import log10


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def calculate_rates(view_count: int, like_count: int, comment_count: int) -> tuple[float, float]:
    if view_count <= 0:
        return 0.0, 0.0
    return like_count / view_count, comment_count / view_count


def freshness_score(published_at: str | None, now: datetime | None = None) -> float:
    published = parse_datetime(published_at)
    if published is None:
        return 0.0

    current = now or datetime.now(timezone.utc)
    age_days = max((current - published).total_seconds() / 86400, 0)
    return max(0.0, 30 - age_days) / 30 * 20


def calculate_hot_score(
    view_count: int,
    like_count: int,
    comment_count: int,
    published_at: str | None,
    is_short: bool,
    now: datetime | None = None,
) -> float:
    like_rate, comment_rate = calculate_rates(view_count, like_count, comment_count)

    view_score = log10(max(view_count, 0) + 1) * 20
    like_score = min(like_rate * 100, 20) * 2
    comment_score = min(comment_rate * 100, 10) * 3
    short_bonus = 5 if is_short else 0

    return round(
        view_score
        + like_score
        + comment_score
        + freshness_score(published_at, now=now)
        + short_bonus,
        2,
    )
