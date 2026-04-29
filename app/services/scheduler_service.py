from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.config import settings
from app.models.auto_fetch_settings import AutoFetchSettings
from app.repositories import app_metadata as app_metadata_repository
from app.services import fetch_service


JOB_KEYWORDS = "auto_fetch_keywords"
JOB_ACCOUNTS = "auto_fetch_accounts"
LOCAL_TIMEZONE = ZoneInfo("Asia/Shanghai")

_scheduler: BackgroundScheduler | None = None


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return

    _scheduler = BackgroundScheduler(timezone=LOCAL_TIMEZONE)
    _scheduler.start()
    refresh_schedule()


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is None:
        return
    _scheduler.shutdown(wait=False)
    _scheduler = None


def refresh_schedule() -> None:
    if _scheduler is None:
        return

    auto_settings = get_auto_fetch_settings()
    _scheduler.remove_all_jobs()

    if not auto_settings.enabled:
        return

    _scheduler.add_job(
        _run_keyword_job,
        trigger=IntervalTrigger(minutes=auto_settings.keyword_interval_minutes, timezone=LOCAL_TIMEZONE),
        id=JOB_KEYWORDS,
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    _scheduler.add_job(
        _run_account_job,
        trigger=IntervalTrigger(minutes=auto_settings.account_interval_minutes, timezone=LOCAL_TIMEZONE),
        id=JOB_ACCOUNTS,
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )


def get_auto_fetch_settings() -> AutoFetchSettings:
    return app_metadata_repository.get_auto_fetch_settings(
        enabled_default=settings.auto_fetch_enabled,
        keyword_interval_default=settings.auto_fetch_keyword_interval_minutes,
        account_interval_default=settings.auto_fetch_account_interval_minutes,
    )


def update_auto_fetch_settings(
    *,
    enabled: bool,
    keyword_interval_minutes: int,
    account_interval_minutes: int,
) -> AutoFetchSettings:
    auto_settings = AutoFetchSettings(
        enabled=enabled,
        keyword_interval_minutes=keyword_interval_minutes,
        account_interval_minutes=account_interval_minutes,
        last_keywords_run_at=get_auto_fetch_settings().last_keywords_run_at,
        last_accounts_run_at=get_auto_fetch_settings().last_accounts_run_at,
    )
    app_metadata_repository.save_auto_fetch_settings(auto_settings)
    refresh_schedule()
    return get_auto_fetch_settings()


def scheduler_status() -> dict[str, str | bool | None]:
    auto_settings = get_auto_fetch_settings()
    keywords_job = _scheduler.get_job(JOB_KEYWORDS) if _scheduler else None
    accounts_job = _scheduler.get_job(JOB_ACCOUNTS) if _scheduler else None
    return {
        "started": _scheduler is not None,
        "enabled": auto_settings.enabled,
        "keywords_next_run_at": _format_datetime(keywords_job.next_run_time if keywords_job else None),
        "accounts_next_run_at": _format_datetime(accounts_job.next_run_time if accounts_job else None),
        "keywords_last_run_at": auto_settings.last_keywords_run_at,
        "accounts_last_run_at": auto_settings.last_accounts_run_at,
    }


def _run_keyword_job() -> None:
    try:
        fetch_service.run_keywords(provider="youtube_api")
    except Exception as exc:
        print(f"[scheduler] keywords auto fetch failed: {exc}")
    finally:
        app_metadata_repository.mark_keywords_run(_now())


def _run_account_job() -> None:
    try:
        fetch_service.run_accounts(provider="youtube_api")
    except Exception as exc:
        print(f"[scheduler] accounts auto fetch failed: {exc}")
    finally:
        app_metadata_repository.mark_accounts_run(_now())


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _format_datetime(value) -> str | None:
    if value is None:
        return None
    return value.astimezone(LOCAL_TIMEZONE).isoformat(timespec="seconds")
