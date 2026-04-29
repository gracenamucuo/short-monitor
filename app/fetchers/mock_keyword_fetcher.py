from app.fetchers.base import FetchResult
from app.models.fetch_rules import FetchRules
from app.models.keyword import Keyword


class MockKeywordFetcher:
    def fetch(self, source: Keyword, rules: FetchRules) -> FetchResult:
        keyword = source.name.strip() or f"keyword-{source.id}"
        label = keyword.lower().replace(" ", "-")

        videos = [
            {
                "youtube_video_id": f"mock_kw_{source.id}_only",
                "title": f"{keyword} keyword-only short idea",
                "url": f"https://www.youtube.com/watch?v=mock_kw_{source.id}_only",
                "shorts_url": f"https://www.youtube.com/shorts/mock_kw_{source.id}_only",
                "thumbnail_url": f"https://img.youtube.com/vi/mock_kw_{source.id}_only/hqdefault.jpg",
                "channel_id": f"mock_kw_channel_{source.id}",
                "channel_title": f"{keyword} Discovery",
                "published_at": "2026-04-10T09:00:00+00:00",
                "duration_seconds": 43,
                "is_short": True,
                "view_count": 42000 + source.id * 1000,
                "like_count": 2600 + source.id * 80,
                "comment_count": 120 + source.id * 8,
                "raw_data": {
                    "provider": "mock",
                    "source_type": "keyword",
                    "source_id": source.id,
                    "case": "keyword_only",
                },
            },
            {
                "youtube_video_id": "mock_keyword_shared_all",
                "title": "Shared keyword trend short",
                "url": "https://www.youtube.com/watch?v=mock_keyword_shared_all",
                "shorts_url": "https://www.youtube.com/shorts/mock_keyword_shared_all",
                "thumbnail_url": "https://img.youtube.com/vi/mock_keyword_shared_all/hqdefault.jpg",
                "channel_id": "mock_shared_keyword_channel",
                "channel_title": "Trend Lab",
                "published_at": "2026-04-12T09:00:00+00:00",
                "duration_seconds": 51,
                "is_short": True,
                "view_count": 168000,
                "like_count": 12400,
                "comment_count": 430,
                "raw_data": {
                    "provider": "mock",
                    "source_type": "keyword",
                    "source_id": source.id,
                    "case": "shared_by_keywords",
                },
            },
            {
                "youtube_video_id": "mock_keyword_account_overlap",
                "title": f"{keyword} overlap with benchmark account",
                "url": "https://www.youtube.com/watch?v=mock_keyword_account_overlap",
                "shorts_url": "https://www.youtube.com/shorts/mock_keyword_account_overlap",
                "thumbnail_url": "https://img.youtube.com/vi/mock_keyword_account_overlap/hqdefault.jpg",
                "channel_id": "mock_overlap_channel",
                "channel_title": "Overlap Creator",
                "published_at": "2026-04-14T09:00:00+00:00",
                "duration_seconds": 39,
                "is_short": True,
                "view_count": 236000,
                "like_count": 17400,
                "comment_count": 690,
                "raw_data": {
                    "provider": "mock",
                    "source_type": "keyword",
                    "source_id": source.id,
                    "source_label": label,
                    "case": "keyword_and_account",
                },
            },
        ]
        videos = videos[: rules.max_results] if rules.max_results else videos
        return FetchResult(
            videos=videos,
            debug_info={
                "provider": "mock",
                "source_type": "keyword",
                "source_id": source.id,
                "raw_candidates_count": len(videos),
                "deduped_video_ids_count": len({video["youtube_video_id"] for video in videos}),
                "hydrated_videos_count": len(videos),
            },
        )
