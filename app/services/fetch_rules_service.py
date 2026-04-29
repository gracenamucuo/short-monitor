from datetime import datetime, timezone

from app.config import settings
from app.models.fetch_rules import FetchRules, SHORT_CONFIDENCE_LEVELS
from app.services.score_service import calculate_rates, parse_datetime


RULE_FIELD_NAMES = (
    "recent_days",
    "min_views",
    "min_like_rate",
    "min_comment_rate",
    "shorts_only",
    "short_confidence_threshold",
    "max_results",
)


def default_fetch_rules(source_type: str) -> FetchRules:
    max_results = (
        settings.youtube_keyword_max_results
        if source_type == "keyword"
        else settings.youtube_account_max_results
    )
    return FetchRules(
        recent_days=30,
        min_views=30000,
        min_like_rate=0.025,
        min_comment_rate=0.0015,
        shorts_only=True,
        short_confidence_threshold="medium",
        max_results=max_results,
    )


def parse_fetch_rules(source_type: str, form: dict[str, str]) -> FetchRules:
    defaults = default_fetch_rules(source_type)
    return FetchRules(
        recent_days=_parse_int(form.get("recent_days"), defaults.recent_days),
        min_views=_parse_int(form.get("min_views"), defaults.min_views),
        min_like_rate=_parse_percent(form.get("min_like_rate"), defaults.min_like_rate),
        min_comment_rate=_parse_percent(form.get("min_comment_rate"), defaults.min_comment_rate),
        shorts_only=(form.get("shorts_only", "true").lower() == "true"),
        short_confidence_threshold=_parse_confidence(
            form.get("short_confidence_threshold"),
            defaults.short_confidence_threshold,
        ),
        max_results=_parse_optional_int(form.get("max_results"), defaults.max_results),
    )


def parse_saved_rule_values(form: dict[str, str]) -> dict[str, int | float | bool | str | None]:
    return {
        "recent_days": _parse_optional_int_or_none(form.get("recent_days")),
        "min_views": _parse_optional_int_or_none(form.get("min_views")),
        "min_like_rate": _parse_optional_percent_or_none(form.get("min_like_rate")),
        "min_comment_rate": _parse_optional_percent_or_none(form.get("min_comment_rate")),
        "shorts_only": _parse_optional_bool(form.get("shorts_only")),
        "short_confidence_threshold": _parse_optional_confidence(
            form.get("short_confidence_threshold")
        ),
        "max_results": _parse_optional_int_or_none(form.get("max_results")),
    }


def source_rule_overrides(source) -> dict[str, int | float | bool | str]:
    overrides: dict[str, int | float | bool | str] = {}
    for field_name in RULE_FIELD_NAMES:
        value = getattr(source, field_name, None)
        if value is not None:
            overrides[field_name] = value
    return overrides


def build_fetch_rules(source_type: str, values: dict[str, int | float | bool | str]) -> FetchRules:
    defaults = default_fetch_rules(source_type).as_dict()
    merged = {**defaults, **values}
    return FetchRules(**merged)


def resolve_fetch_rules(
    source_type: str,
    source=None,
    temporary_overrides: dict[str, int | float | bool | str] | None = None,
) -> FetchRules:
    merged = default_fetch_rules(source_type).as_dict()
    if source is not None:
        merged.update(source_rule_overrides(source))
    if temporary_overrides:
        merged.update({key: value for key, value in temporary_overrides.items() if value is not None})
    return FetchRules(**merged)


def resolve_rule_origin(source_type: str, source=None) -> str:
    if source is None:
        return "system"
    return "source" if source_rule_overrides(source) else "system"


def parse_fetch_rule_overrides(
    source_type: str,
    form: dict[str, str],
) -> dict[str, int | float | bool | str]:
    override_keys = [
        key.strip()
        for key in form.get("rules_override_fields", "").split(",")
        if key.strip() in RULE_FIELD_NAMES
    ]
    if not override_keys:
        return {}

    defaults = parse_fetch_rules(source_type, form)
    values = defaults.as_dict()
    return {key: values[key] for key in override_keys if key in values}


def form_rule_values(rules: FetchRules) -> dict[str, str]:
    return {
        "recent_days": str(rules.recent_days),
        "min_views": str(rules.min_views),
        "min_like_rate": f"{rules.min_like_rate * 100:.2f}",
        "min_comment_rate": f"{rules.min_comment_rate * 100:.2f}",
        "shorts_only": "true" if rules.shorts_only else "false",
        "short_confidence_threshold": rules.short_confidence_threshold,
        "max_results": str(rules.max_results or ""),
    }


def short_confidence(video_data: dict) -> str:
    duration = video_data.get("duration_seconds")
    if isinstance(duration, int):
        if duration <= 60:
            return "high"
        if duration <= 90:
            return "medium"
        if duration <= 180:
            return "low"
        return "none"
    if video_data.get("is_short"):
        return "medium"
    return "none"


def apply_fetch_rules(videos: list[dict], rules: FetchRules) -> tuple[list[dict], dict[str, int]]:
    now = datetime.now(timezone.utc)
    kept: list[dict] = []
    reasons_summary: dict[str, int] = {}

    for video in videos:
        reasons = evaluate_video(video, rules, now)
        if reasons:
            for reason in reasons:
                reasons_summary[reason] = reasons_summary.get(reason, 0) + 1
            continue
        kept.append(video)

    return kept, reasons_summary


def evaluate_video(video: dict, rules: FetchRules, now: datetime) -> list[str]:
    failures: list[str] = []
    view_count = int(video.get("view_count", 0) or 0)
    like_count = int(video.get("like_count", 0) or 0)
    comment_count = int(video.get("comment_count", 0) or 0)
    like_rate, comment_rate = calculate_rates(view_count, like_count, comment_count)
    confidence = short_confidence(video)

    if rules.recent_days > 0:
        published_at = parse_datetime(video.get("published_at"))
        if published_at is None:
            failures.append("missing_published_at")
        else:
            age_days = (now - published_at).total_seconds() / 86400
            if age_days > rules.recent_days:
                failures.append("too_old")

    if view_count < rules.min_views:
        failures.append("min_views")

    if like_rate < rules.min_like_rate:
        failures.append("min_like_rate")

    if comment_rate < rules.min_comment_rate:
        failures.append("min_comment_rate")

    if rules.shorts_only and confidence == "none":
        failures.append("not_short_enough")

    if rules.short_confidence_threshold != "all":
        rank = {"none": 0, "low": 1, "medium": 2, "high": 3}
        if rank.get(confidence, 0) < rank[rules.short_confidence_threshold]:
            failures.append(f"short_confidence_{rules.short_confidence_threshold}")

    return failures


def _parse_int(value: str | None, default: int) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed >= 0 else default


def _parse_optional_int(value: str | None, default: int | None) -> int | None:
    if value is None or value.strip() == "":
        return default
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def _parse_percent(value: str | None, default: float) -> float:
    if value is None or value.strip() == "":
        return default
    try:
        parsed = float(value)
    except ValueError:
        return default
    return parsed / 100 if parsed >= 0 else default


def _parse_confidence(value: str | None, default: str) -> str:
    normalized = (value or "").strip().lower()
    if normalized in SHORT_CONFIDENCE_LEVELS:
        return normalized
    return default


def _parse_optional_int_or_none(value: str | None) -> int | None:
    if value is None or value.strip() == "":
        return None
    try:
        parsed = int(value)
    except ValueError:
        return None
    return parsed if parsed >= 0 else None


def _parse_optional_percent_or_none(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        parsed = float(value)
    except ValueError:
        return None
    return parsed / 100 if parsed >= 0 else None


def _parse_optional_bool(value: str | None) -> bool | None:
    normalized = (value or "").strip().lower()
    if normalized in {"", "default"}:
        return None
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    return None


def _parse_optional_confidence(value: str | None) -> str | None:
    normalized = (value or "").strip().lower()
    if normalized in {"", "default"}:
        return None
    if normalized in SHORT_CONFIDENCE_LEVELS:
        return normalized
    return None
