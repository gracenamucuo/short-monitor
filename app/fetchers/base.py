from dataclasses import dataclass, field
from typing import Protocol

from app.models.fetch_rules import FetchRules


@dataclass(frozen=True)
class FetchResult:
    videos: list[dict]
    debug_info: dict = field(default_factory=dict)


class VideoFetcher(Protocol):
    def fetch(self, source, rules: FetchRules) -> FetchResult:
        pass
