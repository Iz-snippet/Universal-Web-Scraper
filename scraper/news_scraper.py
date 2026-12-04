"""Generic article extraction is handled by the semantic extraction engine."""
from services.extraction_engine import extract_records

def extract_articles(html, base_url, fields=None):
    return extract_records(html, base_url, fields or [])
