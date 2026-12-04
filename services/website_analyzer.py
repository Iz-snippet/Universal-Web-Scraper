"""Classify public pages using response headers and rendered HTML signals."""
from bs4 import BeautifulSoup
import re

def analyze(response):
    content_type=response.headers.get("Content-Type", "")
    text=response.text[:1_000_000]
    soup=BeautifulSoup(text,"html.parser")
    scripts=len(soup.find_all("script"))
    visible=len(soup.get_text(" ",strip=True))
    api=bool(re.search(r"application/ld\+json|__NEXT_DATA__|__NUXT__|application/json",text,re.I))
    if "application/json" in content_type: return {"type":"API-based JSON", "detail":"The response is JSON and can be mapped directly."}
    if api: return {"type":"Structured data available", "detail":"Structured metadata or embedded JSON may be available without browser rendering."}
    if scripts >= 8 and visible < 500: return {"type":"Possibly JavaScript-rendered", "detail":"The initial HTML contains little visible text and many scripts."}
    return {"type":"Static HTML", "detail":"The page includes readable HTML content."}
