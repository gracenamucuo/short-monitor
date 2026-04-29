from app.fetchers.base import FetchResult
from app.models.account import BenchmarkAccount
from app.models.fetch_rules import FetchRules


class MockAccountFetcher:
    def fetch(self, source: BenchmarkAccount, rules: FetchRules) -> FetchResult:
        title = source.title.strip() or f"account-{source.id}"

        videos = [
            {
                "youtube_video_id": f"mock_account_{source.id}_only",
                "title": f"{title} account-only short",
                "url": f"https://www.youtube.com/watch?v=mock_account_{source.id}_only",
                "shorts_url": f"https://www.youtube.com/shorts/mock_account_{source.id}_only",
                "thumbnail_url": f"https://img.youtube.com/vi/mock_account_{source.id}_only/hqdefault.jpg",
                "channel_id": f"mock_account_channel_{source.id}",
                "channel_title": title,
                "published_at": "2026-04-11T10:00:00+00:00",
                "duration_seconds": 36,
                "is_short": True,
                "view_count": 53000 + source.id * 1200,
                "like_count": 3200 + source.id * 90,
                "comment_count": 150 + source.id * 10,
                "raw_data": {
                    "provider": "mock",
                    "source_type": "account",
                    "source_id": source.id,
                    "case": "account_only",
                },
            },
            {
                "youtube_video_id": "mock_account_shared_all",
                "title": "Shared benchmark account short",
                "url": "https://www.youtube.com/watch?v=mock_account_shared_all",
                "shorts_url": "https://www.youtube.com/shorts/mock_account_shared_all",
                "thumbnail_url": "https://img.youtube.com/vi/mock_account_shared_all/hqdefault.jpg",
                "channel_id": "mock_shared_account_channel",
                "channel_title": "Benchmark Network",
                "published_at": "2026-04-13T10:00:00+00:00",
                "duration_seconds": 44,
                "is_short": True,
                "view_count": 142000,
                "like_count": 9600,
                "comment_count": 390,
                "raw_data": {
                    "provider": "mock",
                    "source_type": "account",
                    "source_id": source.id,
                    "case": "shared_by_accounts",
                },
            },
            {
                "youtube_video_id": "mock_keyword_account_overlap",
                "title": f"{title} overlap with keyword discovery",
                "url": "https://www.youtube.com/watch?v=mock_keyword_account_overlap",
                "shorts_url": "https://www.youtube.com/shorts/mock_keyword_account_overlap",
                "thumbnail_url": "https://img.youtube.com/vi/mock_keyword_account_overlap/hqdefault.jpg",
                "channel_id": "mock_overlap_channel",
                "channel_title": title,
                "published_at": "2026-04-14T10:00:00+00:00",
                "duration_seconds": 39,
                "is_short": True,
                "view_count": 240000,
                "like_count": 17800,
                "comment_count": 710,
                "raw_data": {
                    "provider": "mock",
                    "source_type": "account",
                    "source_id": source.id,
                    "case": "keyword_and_account",
                },
            },
        ]
        videos = videos[: rules.max_results] if rules.max_results else videos
        return FetchResult(
            videos=videos,
            debug_info={
                "provider": "mock",
                "source_type": "account",
                "source_id": source.id,
                "raw_candidates_count": len(videos),
                "deduped_video_ids_count": len({video["youtube_video_id"] for video in videos}),
                "hydrated_videos_count": len(videos),
            },
        )
