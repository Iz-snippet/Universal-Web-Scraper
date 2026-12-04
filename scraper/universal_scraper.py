"""Orchestrates safe HTML collection, optional rendering, and official APIs."""
import logging
import time
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from config.api_config import get_api_config
from scraper.base_scraper import ScrapeResult
from scraper.dynamic_scraper import render_page
from scraper.reddit_scraper import fetch_reddit_listing, reddit_listing_url
from scraper.static_scraper import StaticFetcher
from scraper.youtube_scraper import fetch_youtube_video
from services.extraction_engine import extract_json_records, extract_records
from services.website_analyzer import analyze
from utils.validators import validate_public_url

log=logging.getLogger(__name__)

class UniversalScraper:
    def __init__(self, timeout=20, delay=2, obey_robots=True, render_dynamic=False):
        self.fetcher=StaticFetcher(timeout,delay,obey_robots); self.timeout=timeout; self.delay=delay; self.render_dynamic=render_dynamic

    def scrape(self, url, fields, instructions="", max_records=50, max_pages=1, progress=None):
        url=validate_public_url(url)
        max_records=min(500,max(1,int(max_records))); max_pages=min(10,max(1,int(max_pages)))
        result=ScrapeResult(final_url=url)
        p=urlparse(url); cfg=get_api_config()
        if p.hostname and (p.hostname.endswith("youtube.com") or p.hostname.endswith("youtu.be")) and cfg.youtube_configured:
            records=fetch_youtube_video(url,cfg.youtube_key)
            if records is not None:
                result.records=records[:max_records]; result.method="official YouTube Data API v3"; result.pages_visited=1
                result.message="Official API used. Like counts may be unavailable for some videos; API project quotas apply."
                return result
        reddit_url=reddit_listing_url(url)
        if reddit_url and cfg.reddit_configured:
            result.records=fetch_reddit_listing(url,cfg)[:max_records]
            result.final_url=url; result.method="official Reddit API"; result.pages_visited=1
            result.message="Official Reddit API used. Access and rate limits depend on Reddit's current API policy and your app credentials."
            return result
        targets=[reddit_url or url]
        visited=set()
        records=[]
        for page_num in range(max_pages):
            current=targets.pop(0) if targets else None
            if not current or current in visited: break
            visited.add(current)
            if progress: progress(min(.85, .15+.7*page_num/max_pages),f"Fetching page {page_num+1} of at most {max_pages}…")
            try:
                response=self.fetcher.get(current); result.final_url=response.url; result.pages_visited+=1
                if response.headers.get("Content-Type","").startswith("application/json"):
                    try: payload=response.json()
                    except ValueError: payload=None
                    if payload is not None:
                        records.extend(extract_json_records(payload,fields))
                        result.method="API-based JSON"
                        break
                assessment=analyze(response); result.method=assessment["type"]
                html=response.text
                if assessment["type"]=="Possibly JavaScript-rendered" and self.render_dynamic:
                    if progress: progress(.4,"Trying browser rendering…")
                    html=render_page(response.url,self.timeout); result.method="browser-rendered HTML (Playwright)"
                records.extend(extract_records(html,response.url,fields))
                if len(records)>=max_records: break
                if page_num+1<max_pages:
                    soup=BeautifulSoup(html,"html.parser")
                    link=soup.select_one('a[rel="next"], a.next, a[aria-label*="Next"], link[rel="next"]')
                    if link and link.get("href"):
                        candidate=urljoin(response.url,link["href"])
                        if urlparse(candidate).netloc==urlparse(url).netloc: targets.append(candidate)
            except PermissionError:
                raise
            except Exception as exc:
                log.info("Page fetch failed (%s): %s",type(exc).__name__,exc)
                if page_num==0: raise
            if page_num+1<max_pages: time.sleep(max(.5,self.delay))
        result.records=records[:max_records]
        if result.records:
            result.message=f"Analyzed as {result.method}. Collected {len(result.records)} records from {result.pages_visited} page(s)."
        else:
            result.message="The page was reachable, but no records matched the selected fields. Try simpler fields, add CSS selectors, or enable browser rendering when the page appears dynamic."
        if progress: progress(1.0,"Finishing extraction…")
        return result
