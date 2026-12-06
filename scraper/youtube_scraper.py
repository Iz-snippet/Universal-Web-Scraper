"""YouTube Data API v3 search and public video/channel details."""
from urllib.parse import parse_qs, urlparse

import requests


API_ROOT = "https://www.googleapis.com/youtube/v3"
MAX_RESULTS = 500


class YouTubeAPIError(RuntimeError):
    """A safe, user-facing YouTube API error."""


def _request(resource, params, api_key):
    try:
        response = requests.get(
            f"{API_ROOT}/{resource}",
            params={**params, "key": api_key},
            timeout=20,
        )
    except requests.RequestException:
        raise YouTubeAPIError("YouTube API could not be reached. Check the network and retry.") from None

    try:
        payload = response.json()
    except ValueError:
        payload = {}

    if response.status_code >= 400:
        reason = ""
        if isinstance(payload, dict):
            error = payload.get("error")
            errors = error.get("errors", []) if isinstance(error, dict) else []
            if errors and isinstance(errors[0], dict):
                reason = str(errors[0].get("reason", ""))
        if reason in {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"}:
            raise YouTubeAPIError(
                "YouTube API quota or rate limit has been reached. Try again later or review the Google Cloud project quota."
            )
        if response.status_code == 429:
            raise YouTubeAPIError("YouTube API rate limit reached. Try again later.")
        if response.status_code in {401, 403}:
            raise YouTubeAPIError(
                "YouTube API rejected the request. Check the API key, enabled API, and project access."
            )
        raise YouTubeAPIError(f"YouTube API returned HTTP {response.status_code}.")

    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise YouTubeAPIError("YouTube API returned an invalid response.")
    return payload


def _count(value):
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _best_thumbnail(thumbnails):
    if not isinstance(thumbnails, dict):
        return None
    for size in ("maxres", "standard", "high", "medium", "default"):
        thumbnail = thumbnails.get(size)
        if isinstance(thumbnail, dict) and isinstance(thumbnail.get("url"), str):
            return thumbnail["url"]
    return None


def _channel_details(channel_ids, api_key):
    channels = {}
    unique_ids = list(dict.fromkeys(channel_ids))
    for offset in range(0, len(unique_ids), 50):
        ids = unique_ids[offset : offset + 50]
        payload = _request(
            "channels",
            {"part": "snippet,statistics", "id": ",".join(ids), "maxResults": len(ids)},
            api_key,
        )
        for item in payload["items"]:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                raise YouTubeAPIError("YouTube API returned invalid channel data.")
            snippet = item.get("snippet", {})
            stats = item.get("statistics", {})
            if not isinstance(snippet, dict) or not isinstance(stats, dict):
                raise YouTubeAPIError("YouTube API returned invalid channel details.")
            channels[item["id"]] = {
                "channel_description": snippet.get("description"),
                "channel_url": f"https://www.youtube.com/channel/{item['id']}",
                "channel_thumbnail": _best_thumbnail(snippet.get("thumbnails")),
                "channel_subscribers": _count(stats.get("subscriberCount")),
            }
    return channels


def _records(search_items, api_key, detail_items=None):
    detail_by_id = {}
    if detail_items is None:
        video_ids = []
        for item in search_items:
            item_id = item.get("id")
            video_id = item_id.get("videoId") if isinstance(item_id, dict) else item_id
            if isinstance(video_id, str) and video_id:
                video_ids.append(video_id)

        for offset in range(0, len(video_ids), 50):
            ids = video_ids[offset : offset + 50]
            payload = _request(
                "videos",
                {"part": "snippet,statistics", "id": ",".join(ids), "maxResults": len(ids)},
                api_key,
            )
            for item in payload["items"]:
                if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                    raise YouTubeAPIError("YouTube API returned invalid video data.")
                detail_by_id[item["id"]] = item
    else:
        detail_by_id = {item["id"]: item for item in detail_items}

    channel_ids = []
    for item in detail_by_id.values():
        snippet = item.get("snippet", {})
        if isinstance(snippet, dict) and isinstance(snippet.get("channelId"), str):
            channel_ids.append(snippet["channelId"])
    channels = _channel_details(channel_ids, api_key) if channel_ids else {}

    records = []
    for search_item in search_items:
        search_id = search_item.get("id")
        video_id = search_id.get("videoId") if isinstance(search_id, dict) else search_id
        if not isinstance(video_id, str) or not video_id:
            continue
        detail = detail_by_id.get(video_id)
        if not detail:
            continue
        snippet = detail.get("snippet", {})
        stats = detail.get("statistics", {})
        if not isinstance(snippet, dict) or not isinstance(stats, dict):
            raise YouTubeAPIError("YouTube API returned invalid video details.")
        search_snippet = search_item.get("snippet", {})
        if not isinstance(search_snippet, dict):
            search_snippet = {}
        channel_id = snippet.get("channelId") or search_snippet.get("channelId")
        channel_info = channels.get(channel_id, {}) if isinstance(channel_id, str) else {}
        records.append(
            {
                "title": snippet.get("title") or search_snippet.get("title"),
                "description": snippet.get("description") or search_snippet.get("description"),
                "channel": snippet.get("channelTitle") or search_snippet.get("channelTitle"),
                "channel_id": channel_id,
                "channel_description": channel_info.get("channel_description"),
                "channel_url": channel_info.get("channel_url"),
                "channel_thumbnail": channel_info.get("channel_thumbnail"),
                "channel_subscribers": channel_info.get("channel_subscribers"),
                "thumbnail": _best_thumbnail(snippet.get("thumbnails"))
                or _best_thumbnail(search_snippet.get("thumbnails")),
                "views": _count(stats.get("viewCount")),
                "likes": _count(stats.get("likeCount")),
                "comments": _count(stats.get("commentCount")),
                "date": snippet.get("publishedAt") or search_snippet.get("publishedAt"),
                "url": f"https://www.youtube.com/watch?v={video_id}",
            }
        )
    return records


def search_youtube(query, api_key, limit=50):
    """Search public videos, paginate to the requested limit, and enrich API details."""
    if not api_key:
        raise ValueError("YouTube Data API key is not configured.")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Enter a topic to search on YouTube.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_RESULTS:
        raise ValueError(f"Result limit must be between 1 and {MAX_RESULTS}.")

    search_items = []
    seen_video_ids = set()
    page_token = None
    seen_tokens = set()
    while len(search_items) < limit:
        params = {
            "part": "snippet",
            "q": query.strip(),
            "type": "video",
            "maxResults": min(50, limit - len(search_items)),
        }
        if page_token:
            params["pageToken"] = page_token
        payload = _request("search", params, api_key)
        for item in payload["items"]:
            if not isinstance(item, dict) or not isinstance(item.get("id"), dict):
                raise YouTubeAPIError("YouTube API returned invalid search results.")
            video_id = item["id"].get("videoId")
            if isinstance(video_id, str) and video_id and video_id not in seen_video_ids:
                seen_video_ids.add(video_id)
                search_items.append(item)
                if len(search_items) == limit:
                    break

        next_token = payload.get("nextPageToken")
        if not next_token or len(search_items) >= limit:
            break
        if not isinstance(next_token, str) or next_token in seen_tokens:
            raise YouTubeAPIError("YouTube API returned an invalid pagination token.")
        seen_tokens.add(next_token)
        page_token = next_token

    return _records(search_items, api_key)


def fetch_youtube_video(url, api_key):
    """Fetch public snippet, statistics, and channel details for a YouTube video URL."""
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    if hostname in {"youtu.be", "www.youtu.be"}:
        video_id = parsed.path.strip("/").split("/")[0]
    elif hostname in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        video_id = (parse_qs(parsed.query).get("v") or [None])[0]
        if not video_id:
            path = parsed.path.strip("/").split("/")
            if len(path) > 1 and path[0] in {"embed", "shorts", "live", "v"}:
                video_id = path[1]
    else:
        return None
    if not video_id:
        return None
    if not api_key:
        raise ValueError("YouTube Data API key is not configured.")

    payload = _request(
        "videos",
        {"part": "snippet,statistics", "id": video_id, "maxResults": 1},
        api_key,
    )
    if not payload["items"]:
        return []
    item = payload["items"][0]
    if not isinstance(item, dict) or not isinstance(item.get("id"), str):
        raise YouTubeAPIError("YouTube API returned invalid video data.")
    return _records([{"id": item["id"], "snippet": item.get("snippet", {})}], api_key, [item])
