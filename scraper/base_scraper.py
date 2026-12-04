"""Shared scraping result type and polite request helpers."""
from dataclasses import dataclass, field
from typing import Any

@dataclass
class ScrapeResult:
    records: list[dict[str, Any]] = field(default_factory=list)
    final_url: str = ""
    method: str = "static HTML"
    message: str = ""
    pages_visited: int = 0
