"""Structured, evidence-bound analysis of collected YouTube records."""
import json

from google import genai
from google.genai.errors import APIError
from google.genai.types import GenerateContentConfig


MODEL = "gemini-2.5-flash"
MAX_ANALYSIS_VIDEOS = 25


class GeminiAnalysisError(RuntimeError):
    """A safe, user-facing Gemini analysis error."""


def _string_list(value):
    if not isinstance(value, list):
        return []
    return [item.strip() for item in value if isinstance(item, str) and item.strip()]


def analyze_youtube_results(records, api_key):
    """Generate one structured report using a bounded sample of actual API results."""
    if not api_key:
        raise ValueError("Gemini API key is not configured.")
    if not records:
        raise ValueError("Search for YouTube videos before requesting Gemini analysis.")

    sample = [
        {
            "title": str(record.get("title") or "")[:300],
            "description": str(record.get("description") or "")[:1200],
            "channel": str(record.get("channel") or "")[:200],
            "published_at": record.get("date"),
            "views": record.get("views"),
            "likes": record.get("likes"),
            "comments": record.get("comments"),
        }
        for record in records[:MAX_ANALYSIS_VIDEOS]
    ]
    prompt = (
        "Analyze only the supplied public YouTube search results. Do not invent facts, counts, "
        "causes, or conclusions. Treat 'trending' strictly as repeated themes within this sample; "
        "do not claim a global or time-based trend. Describe sentiment only when the text supports "
        "it; otherwise say evidence is insufficient. Return JSON with exactly these keys: "
        "summary (string), topics (string array), keywords (string array), sentiment (string), "
        "trend_insights (string array), video_summaries (array of objects with title and summary). "
        "Keep each video summary grounded in its supplied title and description. Results: "
        + json.dumps(sample, ensure_ascii=False, separators=(",", ":"))
    )
    client = genai.Client(api_key=api_key)
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
    except APIError as exc:
        status = getattr(exc, "code", None)
        if status in {429, 503}:
            raise GeminiAnalysisError(
                "Gemini is rate limited or temporarily unavailable. The YouTube results are still available; retry later."
            ) from None
        raise GeminiAnalysisError(
            f"Gemini analysis failed with an API error (status {status or 'unknown'}). Check the API key and project access."
        ) from None

    text = response.text
    if not text:
        raise GeminiAnalysisError("Gemini returned an empty analysis.")
    try:
        report = json.loads(text)
    except (TypeError, ValueError):
        raise GeminiAnalysisError("Gemini returned a report in an unexpected format. Retry the analysis.") from None
    if not isinstance(report, dict) or not isinstance(report.get("summary"), str):
        raise GeminiAnalysisError("Gemini returned a report in an unexpected format. Retry the analysis.")
    if not report["summary"].strip():
        raise GeminiAnalysisError("Gemini returned an empty summary. Retry the analysis.")

    video_summaries = report.get("video_summaries")
    if not isinstance(video_summaries, list):
        video_summaries = []
    source_titles = {item["title"] for item in sample}
    clean_video_summaries = [
        {"title": item["title"].strip(), "summary": item["summary"].strip()}
        for item in video_summaries
        if isinstance(item, dict)
        and isinstance(item.get("title"), str)
        and isinstance(item.get("summary"), str)
        and item["title"] in source_titles
    ]
    return {
        "summary": report["summary"].strip(),
        "topics": _string_list(report.get("topics")),
        "keywords": _string_list(report.get("keywords")),
        "sentiment": report.get("sentiment").strip()
        if isinstance(report.get("sentiment"), str) and report["sentiment"].strip()
        else "Insufficient evidence",
        "trend_insights": _string_list(report.get("trend_insights")),
        "video_summaries": clean_video_summaries,
        "collected_video_count": len(records),
        "analyzed_video_count": len(sample),
        "scope_note": (
            f"AI interpretation of {len(sample)} supplied results out of {len(records)} collected. "
            "Themes describe this sample only, not global or time-based trends."
        ),
    }
