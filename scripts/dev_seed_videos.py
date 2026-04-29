from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import init_database
from app.repositories import accounts as account_repository
from app.repositories import fetch_runs as fetch_run_repository
from app.repositories import keywords as keyword_repository
from app.repositories import videos as video_repository


def get_or_create_keyword():
    for keyword in keyword_repository.list_keywords():
        if keyword.name == "AI productivity" and keyword.topic == "dev-seed":
            return keyword
    return keyword_repository.create_keyword(
        name="AI productivity",
        topic="dev-seed",
        notes="Created by scripts/dev_seed_videos.py",
    )


def get_or_create_account():
    for account in account_repository.list_accounts():
        if account.title == "Seed Benchmark Account" and account.topic == "dev-seed":
            return account
    return account_repository.create_account(
        title="Seed Benchmark Account",
        url="https://www.youtube.com/@seed-benchmark",
        topic="dev-seed",
        notes="Created by scripts/dev_seed_videos.py",
    )


def upsert_seed_video(video_data, sources):
    video, created = video_repository.upsert_video(video_data)
    for source in sources:
        video_repository.upsert_video_source(
            video_id=video.id,
            source_type=source["source_type"],
            source_id=source["source_id"],
            source_label=source["source_label"],
            fetch_run_id=source["fetch_run_id"],
        )
    video_repository.ensure_user_video_state(video.id)
    return video, created


def main() -> None:
    init_database()

    keyword = get_or_create_keyword()
    account = get_or_create_account()

    keyword_run = fetch_run_repository.create_fetch_run(
        source_type="keyword",
        source_id=keyword.id,
        source_label=keyword.name,
        provider="dev_seed",
    )
    account_run = fetch_run_repository.create_fetch_run(
        source_type="account",
        source_id=account.id,
        source_label=account.title,
        provider="dev_seed",
    )

    keyword_stats = {"found": 0, "inserted": 0, "updated": 0}
    account_stats = {"found": 0, "inserted": 0, "updated": 0}

    keyword_only = {
        "youtube_video_id": "seed_keyword_only_001",
        "title": "Keyword only demo short",
        "url": "https://www.youtube.com/watch?v=seed_keyword_only_001",
        "shorts_url": "https://www.youtube.com/shorts/seed_keyword_only_001",
        "thumbnail_url": "https://img.youtube.com/vi/seed_keyword_only_001/hqdefault.jpg",
        "channel_id": "seed_channel_keyword",
        "channel_title": "Keyword Discovery Channel",
        "published_at": "2026-04-01T10:00:00+00:00",
        "duration_seconds": 42,
        "is_short": True,
        "view_count": 120000,
        "like_count": 8400,
        "comment_count": 310,
        "raw_data": {"seed_case": "keyword_only"},
    }
    account_only = {
        "youtube_video_id": "seed_account_only_001",
        "title": "Account only demo short",
        "url": "https://www.youtube.com/watch?v=seed_account_only_001",
        "shorts_url": "https://www.youtube.com/shorts/seed_account_only_001",
        "thumbnail_url": "https://img.youtube.com/vi/seed_account_only_001/hqdefault.jpg",
        "channel_id": "seed_channel_account",
        "channel_title": account.title,
        "published_at": "2026-04-03T10:00:00+00:00",
        "duration_seconds": 35,
        "is_short": True,
        "view_count": 98000,
        "like_count": 5200,
        "comment_count": 180,
        "raw_data": {"seed_case": "account_only"},
    }
    shared = {
        "youtube_video_id": "seed_shared_001",
        "title": "Shared source demo short",
        "url": "https://www.youtube.com/watch?v=seed_shared_001",
        "shorts_url": "https://www.youtube.com/shorts/seed_shared_001",
        "thumbnail_url": "https://img.youtube.com/vi/seed_shared_001/hqdefault.jpg",
        "channel_id": "seed_channel_shared",
        "channel_title": account.title,
        "published_at": "2026-04-05T10:00:00+00:00",
        "duration_seconds": 51,
        "is_short": True,
        "view_count": 220000,
        "like_count": 16400,
        "comment_count": 620,
        "raw_data": {"seed_case": "keyword_and_account"},
    }

    for video_data in [keyword_only, shared]:
        _, created = upsert_seed_video(
            video_data,
            [
                {
                    "source_type": "keyword",
                    "source_id": keyword.id,
                    "source_label": keyword.name,
                    "fetch_run_id": keyword_run.id,
                }
            ],
        )
        keyword_stats["found"] += 1
        keyword_stats["inserted" if created else "updated"] += 1

    for video_data in [account_only, shared]:
        _, created = upsert_seed_video(
            video_data,
            [
                {
                    "source_type": "account",
                    "source_id": account.id,
                    "source_label": account.title,
                    "fetch_run_id": account_run.id,
                }
            ],
        )
        account_stats["found"] += 1
        account_stats["inserted" if created else "updated"] += 1

    fetch_run_repository.update_fetch_run(
        keyword_run.id,
        status="success",
        total_found=keyword_stats["found"],
        total_inserted=keyword_stats["inserted"],
        total_updated=keyword_stats["updated"],
    )
    fetch_run_repository.update_fetch_run(
        account_run.id,
        status="success",
        total_found=account_stats["found"],
        total_inserted=account_stats["inserted"],
        total_updated=account_stats["updated"],
    )

    print("Seed complete.")
    print(f"Keyword source id: {keyword.id}")
    print(f"Account source id: {account.id}")
    print(f"Videos in database: {len(video_repository.list_videos())}")
    print("Run this script again to verify youtube_video_id upsert and source de-duplication.")


if __name__ == "__main__":
    main()
