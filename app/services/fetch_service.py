from dataclasses import dataclass

from app.config import settings
from app.fetchers.mock_account_fetcher import MockAccountFetcher
from app.fetchers.mock_keyword_fetcher import MockKeywordFetcher
from app.fetchers.youtube_account_fetcher import YouTubeAccountFetcher
from app.fetchers.youtube_keyword_fetcher import YouTubeKeywordFetcher
from app.models.account import BenchmarkAccount
from app.models.fetch_rules import FetchRules
from app.models.keyword import Keyword
from app.repositories import accounts as account_repository
from app.repositories import fetch_runs as fetch_run_repository
from app.repositories import keywords as keyword_repository
from app.repositories import videos as video_repository
from app.services import fetch_rules_service


@dataclass(frozen=True)
class FetchSummary:
    source_type: str
    provider: str
    sources_processed: int
    total_found: int
    total_inserted: int
    total_updated: int
    failures: int
    message: str


def _enabled_keywords() -> list[Keyword]:
    return [keyword for keyword in keyword_repository.list_keywords() if keyword.enabled]


def _enabled_accounts() -> list[BenchmarkAccount]:
    return [account for account in account_repository.list_accounts() if account.enabled]


def _provider_fetcher(provider: str, source_type: str):
    if provider == "mock":
        return MockKeywordFetcher() if source_type == "keyword" else MockAccountFetcher()
    if provider == "youtube_api":
        return YouTubeKeywordFetcher() if source_type == "keyword" else YouTubeAccountFetcher()
    raise ValueError("Unsupported provider")


def _ingest_source(
    source,
    source_type: str,
    provider: str,
    fetcher,
    rules: FetchRules,
) -> tuple[int, int, int, bool]:
    label = source.name if source_type == "keyword" else source.title
    fetch_run = fetch_run_repository.create_fetch_run(
        source_type=source_type,
        source_id=source.id,
        source_label=label,
        provider=provider,
        debug_info={
            "stage": "started",
            "provider": provider,
            "source_label": label,
            "applied_rules": rules.as_dict(),
        },
    )

    try:
        fetch_result = fetcher.fetch(source, rules)
        raw_videos = fetch_result.videos
        kept_videos, filtered_reasons = fetch_rules_service.apply_fetch_rules(raw_videos, rules)
        inserted = 0
        updated = 0

        for video_data in kept_videos:
            video, created = video_repository.upsert_video(video_data)
            video_repository.upsert_video_source(
                video_id=video.id,
                source_type=source_type,
                source_id=source.id,
                source_label=label,
                fetch_run_id=fetch_run.id,
            )
            if created:
                inserted += 1
            else:
                updated += 1

        debug_info = {
            **fetch_result.debug_info,
            "applied_rules": rules.as_dict(),
            "kept_after_filters": len(kept_videos),
            "filtered_out_count": max(len(raw_videos) - len(kept_videos), 0),
            "filtered_reasons_summary": filtered_reasons,
            "processed_video_ids": len(kept_videos),
            "inserted_count": inserted,
            "updated_count": updated,
        }
        fetch_run_repository.update_fetch_run(
            fetch_run.id,
            status="success",
            total_found=len(kept_videos),
            total_inserted=inserted,
            total_updated=updated,
            debug_info=debug_info,
        )
        return len(kept_videos), inserted, updated, False
    except Exception as exc:
        fetch_run_repository.update_fetch_run(
            fetch_run.id,
            status="failed",
            error_message=str(exc),
            debug_info={
                "provider": provider,
                "source_label": label,
                "applied_rules": rules.as_dict(),
                "error": str(exc),
            },
        )
        return 0, 0, 0, True


def run_keywords(
    provider: str = "mock",
    source_id: int | None = None,
    rules: FetchRules | None = None,
    rule_overrides: dict[str, int | float | bool | str] | None = None,
) -> FetchSummary:
    keywords = _enabled_keywords()
    if source_id is not None:
        keywords = [keyword for keyword in keywords if keyword.id == source_id]
    if not keywords:
        return FetchSummary("keyword", provider, 0, 0, 0, 0, 0, "没有启用的关键词。")

    if provider == "youtube_api" and not settings.youtube_api_key:
        return FetchSummary("keyword", provider, 0, 0, 0, 0, 0, "YOUTUBE_API_KEY 未配置，无法使用 youtube_api。")

    fetcher = _provider_fetcher(provider, "keyword")
    found = inserted = updated = failures = 0

    for keyword in keywords:
        active_rules = rules or fetch_rules_service.resolve_fetch_rules(
            "keyword",
            source=keyword,
            temporary_overrides=rule_overrides,
        )
        source_found, source_inserted, source_updated, failed = _ingest_source(
            keyword,
            "keyword",
            provider,
            fetcher,
            active_rules,
        )
        found += source_found
        inserted += source_inserted
        updated += source_updated
        failures += 1 if failed else 0

    return FetchSummary(
        "keyword",
        provider,
        len(keywords),
        found,
        inserted,
        updated,
        failures,
        f"关键词 {provider} 抓取完成：处理 {len(keywords)} 个关键词，发现 {found} 条视频。",
    )


def run_enabled_keywords(provider: str = "mock", rules: FetchRules | None = None) -> FetchSummary:
    return run_keywords(provider=provider, source_id=None, rules=rules)


def run_accounts(
    provider: str = "mock",
    source_id: int | None = None,
    rules: FetchRules | None = None,
    rule_overrides: dict[str, int | float | bool | str] | None = None,
) -> FetchSummary:
    accounts = _enabled_accounts()
    if source_id is not None:
        accounts = [account for account in accounts if account.id == source_id]
    if not accounts:
        return FetchSummary("account", provider, 0, 0, 0, 0, 0, "没有启用的对标账号。")

    if provider == "youtube_api" and not settings.youtube_api_key:
        return FetchSummary("account", provider, 0, 0, 0, 0, 0, "YOUTUBE_API_KEY 未配置，无法使用 youtube_api。")

    fetcher = _provider_fetcher(provider, "account")
    found = inserted = updated = failures = 0

    for account in accounts:
        active_rules = rules or fetch_rules_service.resolve_fetch_rules(
            "account",
            source=account,
            temporary_overrides=rule_overrides,
        )
        source_found, source_inserted, source_updated, failed = _ingest_source(
            account,
            "account",
            provider,
            fetcher,
            active_rules,
        )
        found += source_found
        inserted += source_inserted
        updated += source_updated
        failures += 1 if failed else 0

    return FetchSummary(
        "account",
        provider,
        len(accounts),
        found,
        inserted,
        updated,
        failures,
        f"账号 {provider} 抓取完成：处理 {len(accounts)} 个账号，发现 {found} 条视频。",
    )


def run_enabled_accounts(provider: str = "mock", rules: FetchRules | None = None) -> FetchSummary:
    return run_accounts(provider=provider, source_id=None, rules=rules)
