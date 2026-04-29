from urllib.parse import urlparse

from app.config import settings
from app.fetchers import youtube_client
from app.fetchers.base import FetchResult
from app.fetchers.youtube_client import YouTubeApiError
from app.models.account import BenchmarkAccount
from app.models.fetch_rules import FetchRules


class YouTubeAccountFetcher:
    def fetch(self, source: BenchmarkAccount, rules: FetchRules) -> FetchResult:
        resolved_by = "unknown"
        channel_id, resolved_by = self._resolve_channel_id(source)
        if not channel_id:
            raise YouTubeApiError("Could not resolve channel ID from channel_id / handle / URL / title.")

        uploads_playlist_id = youtube_client.get_uploads_playlist_id(channel_id)
        if not uploads_playlist_id:
            return FetchResult(
                videos=[],
                debug_info={
                    "provider": "youtube_api",
                    "source_type": "account",
                    "resolved_channel_id": channel_id,
                    "resolved_by": resolved_by,
                    "uploads_playlist_id": None,
                    "raw_candidates_count": 0,
                    "deduped_video_ids_count": 0,
                    "hydrated_videos_count": 0,
                },
            )

        video_ids = youtube_client.get_recent_upload_video_ids(
            uploads_playlist_id,
            max_results=rules.max_results or settings.youtube_account_max_results,
        )
        videos = youtube_client.get_videos(video_ids)
        payloads = [youtube_client.build_video_payload(video) for video in videos]
        return FetchResult(
            videos=payloads,
            debug_info={
                "provider": "youtube_api",
                "source_type": "account",
                "resolved_channel_id": channel_id,
                "resolved_by": resolved_by,
                "uploads_playlist_id": uploads_playlist_id,
                "raw_candidates_count": len(video_ids),
                "deduped_video_ids_count": len(video_ids),
                "hydrated_videos_count": len(videos),
            },
        )

    def _resolve_channel_id(self, source: BenchmarkAccount) -> tuple[str | None, str]:
        if source.channel_id:
            return source.channel_id, "channel_id"

        handle = (source.handle or "").strip()
        if handle:
            return youtube_client.search_channel_by_query(handle if handle.startswith("@") else f"@{handle}"), "handle"

        url = (source.url or "").strip()
        if url:
            parsed = urlparse(url)
            path = parsed.path.strip("/")
            if path.startswith("channel/"):
                return path.split("/", 1)[1], "url.channel"
            if path.startswith("@"):
                return youtube_client.search_channel_by_query(path), "url.handle"
            if path.startswith("user/"):
                username = path.split("/", 1)[1]
                return youtube_client.get_channel_by_username(username), "url.username"

        if source.title:
            return youtube_client.search_channel_by_query(source.title), "title_search"
        return None, "unresolved"
