from app.database import get_connection
from app.models.auto_fetch_settings import AutoFetchSettings


AUTO_FETCH_ENABLED_KEY = "auto_fetch_enabled"
AUTO_FETCH_KEYWORD_INTERVAL_KEY = "auto_fetch_keyword_interval_minutes"
AUTO_FETCH_ACCOUNT_INTERVAL_KEY = "auto_fetch_account_interval_minutes"
AUTO_FETCH_LAST_KEYWORDS_RUN_KEY = "auto_fetch_last_keywords_run_at"
AUTO_FETCH_LAST_ACCOUNTS_RUN_KEY = "auto_fetch_last_accounts_run_at"


def get_value(key: str, default: str = "") -> str:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT value FROM app_metadata WHERE key = ?",
            (key,),
        ).fetchone()
    return row["value"] if row else default


def set_value(key: str, value: str) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO app_metadata (key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )


def get_auto_fetch_settings(
    *,
    enabled_default: bool,
    keyword_interval_default: int,
    account_interval_default: int,
) -> AutoFetchSettings:
    return AutoFetchSettings(
        enabled=_parse_bool(get_value(AUTO_FETCH_ENABLED_KEY, str(enabled_default).lower()), enabled_default),
        keyword_interval_minutes=_parse_int(
            get_value(AUTO_FETCH_KEYWORD_INTERVAL_KEY, str(keyword_interval_default)),
            keyword_interval_default,
        ),
        account_interval_minutes=_parse_int(
            get_value(AUTO_FETCH_ACCOUNT_INTERVAL_KEY, str(account_interval_default)),
            account_interval_default,
        ),
        last_keywords_run_at=get_value(AUTO_FETCH_LAST_KEYWORDS_RUN_KEY, "") or None,
        last_accounts_run_at=get_value(AUTO_FETCH_LAST_ACCOUNTS_RUN_KEY, "") or None,
    )


def save_auto_fetch_settings(settings: AutoFetchSettings) -> None:
    set_value(AUTO_FETCH_ENABLED_KEY, "true" if settings.enabled else "false")
    set_value(AUTO_FETCH_KEYWORD_INTERVAL_KEY, str(settings.keyword_interval_minutes))
    set_value(AUTO_FETCH_ACCOUNT_INTERVAL_KEY, str(settings.account_interval_minutes))


def mark_keywords_run(timestamp: str) -> None:
    set_value(AUTO_FETCH_LAST_KEYWORDS_RUN_KEY, timestamp)


def mark_accounts_run(timestamp: str) -> None:
    set_value(AUTO_FETCH_LAST_ACCOUNTS_RUN_KEY, timestamp)


def _parse_bool(value: str, default: bool) -> bool:
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes", "on"}:
        return True
    if normalized in {"false", "0", "no", "off"}:
        return False
    return default


def _parse_int(value: str, default: int) -> int:
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed > 0 else default
