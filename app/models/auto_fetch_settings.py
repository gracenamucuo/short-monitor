from dataclasses import dataclass


@dataclass(frozen=True)
class AutoFetchSettings:
    enabled: bool
    keyword_interval_minutes: int
    account_interval_minutes: int
    last_keywords_run_at: str | None = None
    last_accounts_run_at: str | None = None
