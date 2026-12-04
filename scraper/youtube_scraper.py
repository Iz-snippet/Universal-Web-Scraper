"""YouTube Data API v3 search adapter."""
from urllib.parse import parse_qs, urlparse
import requests
import httpx

def search_youtube(query, api_key, limit=50):
    if not api_key: raise ValueError("YouTube Data API key is not configured.")
    params={"part":"snippet","q":query,"type":"video","maxResults":min(50,limit),"key":api_key}
    response=requests.get("https://www.googleapis.com/youtube/v3/search",params=params,timeout=20); response.raise_for_status()
    rows=[]
    for item in response.json().get("items", []):
        snippet=item.get("snippet", {}); video=item.get("id", {}).get("videoId")
        rows.append({"title":snippet.get("title"),"channel":snippet.get("channelTitle"),"description":snippet.get("description"),"url":f"https://www.youtube.com/watch?v={video}" if video else None,"date":snippet.get("publishedAt")})
    return rows

def fetch_youtube_video(url, api_key):
    """Fetch public snippet and statistics for the video in a YouTube URL."""
    parsed=urlparse(url)
    video_id=(parse_qs(parsed.query).get("v") or [None])[0]
    if parsed.hostname and parsed.hostname.lower() in {"youtu.be", "www.youtu.be"}:
        video_id=parsed.path.strip("/").split("/")[0]
    if not video_id: return None
    if not api_key: raise ValueError("YouTube Data API key is not configured.")
    try:
        response=httpx.get("https://www.googleapis.com/youtube/v3/videos",params={"part":"snippet,statistics","id":video_id,"key":api_key},timeout=20,follow_redirects=False)
    except httpx.RequestError:
        raise RuntimeError("YouTube API could not be reached.") from None
    if response.status_code >= 400:
        raise RuntimeError(f"YouTube API returned HTTP {response.status_code}. Check the API key, quota, and project access.")
    items=response.json().get("items",[])
    if not items: return []
    video=items[0]; snippet=video.get("snippet",{}); stats=video.get("statistics",{})
    return [{"title":snippet.get("title"),"channel":snippet.get("channelTitle"),"description":snippet.get("description"),"url":f"https://www.youtube.com/watch?v={video_id}","date":snippet.get("publishedAt"),"views":stats.get("viewCount"),"likes":stats.get("likeCount")}]
