from dataclasses import dataclass


@dataclass(frozen=True)
class FetchRun:
    id: int
    source_type: str
    source_id: int
    source_label: str
    provider: str
    status: str
    started_at: str
    finished_at: str | None
    total_found: int
    total_inserted: int
    total_updated: int
    error_message: str
    debug_info: str
