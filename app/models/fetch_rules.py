from dataclasses import asdict, dataclass


SHORT_CONFIDENCE_LEVELS = ("all", "high", "medium", "low")


@dataclass(frozen=True)
class FetchRules:
    recent_days: int
    min_views: int
    min_like_rate: float
    min_comment_rate: float
    shorts_only: bool
    short_confidence_threshold: str
    max_results: int | None = None

    def as_dict(self) -> dict:
        return asdict(self)
