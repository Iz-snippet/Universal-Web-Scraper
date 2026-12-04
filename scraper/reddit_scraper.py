"""Reddit public JSON adapter; use public listing endpoints only."""
from urllib.parse import urlparse
import requests

def reddit_listing_url(url):
    parsed = urlparse(url)
    if not parsed.hostname or not (parsed.hostname.lower() == "reddit.com" or parsed.hostname.lower().endswith(".reddit.com")): return None
    path = parsed.path.rstrip("/")
    if not path: path = "/"
    return f"https://www.reddit.com{path}.json?limit=100"

def parse_reddit(payload):
    children = payload.get("data", {}).get("children", []) if isinstance(payload, dict) else []
    rows=[]
    for item in children:
        p=item.get("data", {})
        rows.append({"title":p.get("title"),"content":p.get("selftext"),"subreddit":p.get("subreddit"),"username":p.get("author"),"score":p.get("score"),"comments":p.get("num_comments"),"url":"https://www.reddit.com"+p.get("permalink", ""),"date":p.get("created_utc")})
    return rows

def fetch_reddit_listing(url, config):
    """Use Reddit's OAuth API with the user's registered application credentials."""
    api_url=reddit_listing_url(url)
    if not api_url: return None
    token_response=requests.post("https://www.reddit.com/api/v1/access_token",auth=(config.reddit_client_id,config.reddit_client_secret),data={"grant_type":"client_credentials"},headers={"User-Agent":config.reddit_user_agent},timeout=20)
    if token_response.status_code in (401,403):
        raise PermissionError("Reddit rejected the configured API credentials. Check the app ID, secret, and user agent.")
    token_response.raise_for_status()
    token=token_response.json().get("access_token")
    if not token: raise RuntimeError("Reddit did not return an API access token.")
    api_url=api_url.replace("https://www.reddit.com/","https://oauth.reddit.com/")
    response=requests.get(api_url,headers={"Authorization":f"Bearer {token}","User-Agent":config.reddit_user_agent},timeout=20)
    if response.status_code in (401,403,429):
        raise PermissionError(f"Reddit API denied the request (HTTP {response.status_code}); review API access and rate limits.")
    response.raise_for_status()
    return parse_reddit(response.json())
