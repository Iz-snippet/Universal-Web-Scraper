"""Small text and field helper utilities."""
import re

FIELD_WORDS = {
    "title": ["title", "titles", "headline", "headlines", "name", "names"], "description": ["description", "descriptions", "summary", "summaries", "content", "text"],
    "author": ["author", "authors", "username", "usernames", "channel name", "publisher"], "date": ["date", "dates", "published", "publication date", "publication dates"],
    "url": ["url", "link"], "price": ["price", "cost"], "rating": ["rating", "stars"],
    "score": ["score", "scores", "votes"], "comments": ["comments", "comment count", "comment counts"], "views": ["view count", "view counts", "views"], "likes": ["likes", "like count", "like counts"],
}

def suggest_fields(instruction: str):
    text = (instruction or "").lower()
    found = []
    for field, words in FIELD_WORDS.items():
        if any(re.search(r"\b" + re.escape(w) + r"\b", text) for w in words):
            found.append(field)
    return found
