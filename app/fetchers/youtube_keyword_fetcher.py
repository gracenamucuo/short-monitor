from app.config import settings
from app.fetchers import youtube_client
from app.fetchers.base import FetchResult
from app.models.fetch_rules import FetchRules
from app.models.keyword import Keyword


class YouTubeKeywordFetcher:
    def fetch(self, source: Keyword, rules: FetchRules) -> FetchResult:
        items = youtube_client.search_videos_by_keyword(
            source.name,
            max_results=rules.max_results or settings.youtube_keyword_max_results,
        )
        raw_candidates = len(items)
        video_ids = list(
            dict.fromkeys(
                [item.get("id", {}).get("videoId") for item in items if item.get("id", {}).get("videoId")]
            )
        )
        videos = youtube_client.get_videos(video_ids)
        payloads = [youtube_client.build_video_payload(video) for video in videos]
        return FetchResult(
            videos=payloads,
            debug_info={
                "provider": "youtube_api",
                "source_type": "keyword",
                "query": source.name,
                "raw_candidates_count": raw_candidates,
                "deduped_video_ids_count": len(video_ids),
                "hydrated_videos_count": len(videos),
            },
        )
