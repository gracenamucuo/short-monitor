import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html import unescape
from re import match

from app.config import settings


class YouTubeApiError(RuntimeError):
    pass


REQUEST_TIMEOUT_SECONDS = 20
MAX_RETRIES = 2

CHANNEL_SEARCH_CACHE: dict[str, str | None] = {}
USERNAME_CHANNEL_CACHE: dict[str, str | None] = {}
UPLOADS_PLAYLIST_CACHE: dict[str, str | None] = {}


def _build_url(path: str, params: dict[str, str]) -> str:
    query = urllib.parse.urlencode(params)
    return f"https://www.googleapis.com/youtube/v3/{path}?{query}"


def _request(path: str, params: dict[str, str]) -> dict:
    if not settings.youtube_api_key:
        raise YouTubeApiError("YOUTUBE_API_KEY is not configured.")

    request_url = _build_url(path, {**params, "key": settings.youtube_api_key})
    request = urllib.request.Request(
        request_url,
        headers={"Accept": "application/json", "User-Agent": "YouTubeShortsCatcher/1.0"},
    )

    last_error = "Unknown error"
    for attempt in range(MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                payload = json.loads(body)
                last_error = payload.get("error", {}).get("message", body)
            except json.JSONDecodeError:
                last_error = body or str(exc)
            if exc.code in {429, 500, 502, 503, 504} and attempt < MAX_RETRIES:
                time.sleep(1 + attempt)
                continue
            raise YouTubeApiError(last_error) from exc
        except urllib.error.URLError as exc:
            last_error = str(exc.reason)
            if attempt < MAX_RETRIES:
                time.sleep(1 + attempt)
                continue
            raise YouTubeApiError(last_error) from exc
    raise YouTubeApiError(last_error)


def search_videos_by_keyword(keyword: str, max_results: int) -> list[dict]:
    data = _request(
        "search",
        {
            "part": "snippet",
            "q": keyword,
            "type": "video",
            "videoDuration": "short",
            "maxResults": str(max_results),
        },
    )
    return data.get("items", [])


def search_channel_by_query(query: str) -> str | None:
    cache_key = query.strip().lower()
    if cache_key in CHANNEL_SEARCH_CACHE:
        return CHANNEL_SEARCH_CACHE[cache_key]
    data = _request(
        "search",
        {
            "part": "snippet",
            "q": query,
            "type": "channel",
            "maxResults": "1",
        },
    )
    items = data.get("items", [])
    if not items:
        CHANNEL_SEARCH_CACHE[cache_key] = None
        return None
    channel_id = items[0].get("id", {}).get("channelId")
    CHANNEL_SEARCH_CACHE[cache_key] = channel_id
    return channel_id


def get_channel_by_username(username: str) -> str | None:
    cache_key = username.strip().lower()
    if cache_key in USERNAME_CHANNEL_CACHE:
        return USERNAME_CHANNEL_CACHE[cache_key]
    data = _request(
        "channels",
        {
            "part": "id",
            "forUsername": username,
            "maxResults": "1",
        },
    )
    items = data.get("items", [])
    if not items:
        USERNAME_CHANNEL_CACHE[cache_key] = None
        return None
    channel_id = items[0].get("id")
    USERNAME_CHANNEL_CACHE[cache_key] = channel_id
    return channel_id


def get_uploads_playlist_id(channel_id: str) -> str | None:
    if channel_id in UPLOADS_PLAYLIST_CACHE:
        return UPLOADS_PLAYLIST_CACHE[channel_id]
    data = _request(
        "channels",
        {
            "part": "contentDetails",
            "id": channel_id,
            "maxResults": "1",
        },
    )
    items = data.get("items", [])
    if not items:
        UPLOADS_PLAYLIST_CACHE[channel_id] = None
        return None
    uploads = items[0].get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
    UPLOADS_PLAYLIST_CACHE[channel_id] = uploads
    return uploads


def get_recent_upload_video_ids(playlist_id: str, max_results: int) -> list[str]:
    data = _request(
        "playlistItems",
        {
            "part": "contentDetails,snippet",
            "playlistId": playlist_id,
            "maxResults": str(max_results),
        },
    )
    video_ids: list[str] = []
    for item in data.get("items", []):
        video_id = item.get("contentDetails", {}).get("videoId")
        if video_id:
            video_ids.append(video_id)
    return list(dict.fromkeys(video_ids))


def get_videos(video_ids: list[str]) -> list[dict]:
    if not video_ids:
        return []
    video_ids = list(dict.fromkeys(video_ids))
    data = _request(
        "videos",
        {
            "part": "snippet,contentDetails,statistics",
            "id": ",".join(video_ids),
            "maxResults": str(len(video_ids)),
        },
    )
    return data.get("items", [])


def parse_duration_to_seconds(value: str | None) -> int | None:
    if not value:
        return None

    pattern = r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$"
    matched = match(pattern, value)
    if not matched:
        return None

    hours = int(matched.group(1) or 0)
    minutes = int(matched.group(2) or 0)
    seconds = int(matched.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


def build_video_payload(item: dict) -> dict:
    snippet = item.get("snippet", {})
    statistics = item.get("statistics", {})
    duration_seconds = parse_duration_to_seconds(item.get("contentDetails", {}).get("duration"))
    thumbnails = snippet.get("thumbnails", {})
    thumbnail = (
        thumbnails.get("high", {}).get("url")
        or thumbnails.get("medium", {}).get("url")
        or thumbnails.get("default", {}).get("url")
        or ""
    )
    video_id = item.get("id", "")
    published_at = snippet.get("publishedAt")
    published_dt = None
    if published_at:
        try:
            published_dt = datetime.fromisoformat(published_at.replace("Z", "+00:00")).astimezone(timezone.utc)
            published_at = published_dt.isoformat(timespec="seconds")
        except ValueError:
            pass

    return {
        "youtube_video_id": video_id,
        "title": unescape(snippet.get("title", "")),
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "shorts_url": f"https://www.youtube.com/shorts/{video_id}",
        "thumbnail_url": thumbnail,
        "channel_id": snippet.get("channelId", ""),
        "channel_title": snippet.get("channelTitle", ""),
        "published_at": published_at,
        "duration_seconds": duration_seconds,
        "is_short": duration_seconds is not None and duration_seconds <= 60,
        "view_count": int(statistics.get("viewCount", 0) or 0),
        "like_count": int(statistics.get("likeCount", 0) or 0),
        "comment_count": int(statistics.get("commentCount", 0) or 0),
        "raw_data": item,
    }
