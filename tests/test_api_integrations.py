"""Focused tests for official API response handling."""
import json
import os
import unittest
from unittest.mock import patch

from config.api_config import get_api_config
from scraper.youtube_scraper import YouTubeAPIError, search_youtube
from services.gemini_analysis import analyze_youtube_results
from google.genai.errors import APIError


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def json(self):
        return self.payload


class YouTubeAPITests(unittest.TestCase):
    def test_paginated_search_enriches_public_video_and_channel_details(self):
        def fake_get(url, params, timeout):
            self.assertEqual(timeout, 20)
            if url.endswith("/search"):
                if params.get("pageToken"):
                    return FakeResponse(
                        {
                            "items": [
                                {
                                    "id": {"videoId": "video-2"},
                                    "snippet": {"title": "Second search title"},
                                }
                            ]
                        }
                    )
                return FakeResponse(
                    {
                        "items": [
                            {
                                "id": {"videoId": "video-1"},
                                "snippet": {
                                    "title": "Search title",
                                    "channelId": "channel-1",
                                    "thumbnails": {"medium": {"url": "https://img.test/thumb.jpg"}},
                                },
                            }
                        ],
                        "nextPageToken": "next-page",
                    }
                )
            if url.endswith("/videos"):
                ids = params["id"].split(",")
                return FakeResponse(
                    {
                        "items": [
                            {
                                "id": video_id,
                                "snippet": {
                                    "title": f"Title {video_id}",
                                    "description": "Public video description",
                                    "channelId": "channel-1",
                                    "channelTitle": "Example channel",
                                    "publishedAt": "2025-01-02T03:04:05Z",
                                    "thumbnails": {"high": {"url": "https://img.test/video.jpg"}},
                                },
                                "statistics": {
                                    "viewCount": "123",
                                    "likeCount": "7",
                                    "commentCount": "2",
                                },
                            }
                            for video_id in ids
                        ]
                    }
                )
            if url.endswith("/channels"):
                return FakeResponse(
                    {
                        "items": [
                            {
                                "id": "channel-1",
                                "snippet": {
                                    "description": "Public channel details",
                                    "thumbnails": {"default": {"url": "https://img.test/channel.jpg"}},
                                },
                                "statistics": {"subscriberCount": "56"},
                            }
                        ]
                    }
                )
            self.fail(f"Unexpected YouTube endpoint: {url}")

        with patch("scraper.youtube_scraper.requests.get", side_effect=fake_get):
            records = search_youtube("public topic", "test-key", limit=2)

        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["title"], "Title video-1")
        self.assertEqual(records[0]["description"], "Public video description")
        self.assertEqual(records[0]["channel"], "Example channel")
        self.assertEqual(records[0]["channel_description"], "Public channel details")
        self.assertEqual(records[0]["channel_subscribers"], 56)
        self.assertEqual(records[0]["thumbnail"], "https://img.test/video.jpg")
        self.assertEqual(records[0]["views"], 123)
        self.assertEqual(records[0]["likes"], 7)
        self.assertEqual(records[0]["comments"], 2)
        self.assertEqual(records[0]["date"], "2025-01-02T03:04:05Z")

    def test_quota_errors_are_actionable_and_do_not_expose_payload(self):
        response = FakeResponse(
            {"error": {"errors": [{"reason": "quotaExceeded"}]}},
            status_code=403,
        )
        with patch("scraper.youtube_scraper.requests.get", return_value=response):
            with self.assertRaisesRegex(YouTubeAPIError, "quota or rate limit"):
                search_youtube("topic", "test-key", limit=1)

    def test_query_key_and_limit_validation(self):
        with self.assertRaisesRegex(ValueError, "key is not configured"):
            search_youtube("topic", "", limit=1)
        with self.assertRaisesRegex(ValueError, "between 1 and"):
            search_youtube("topic", "test-key", limit=501)


class GeminiAnalysisTests(unittest.TestCase):
    def test_report_is_structured_and_identifies_sample_scope(self):
        response = type(
            "Response",
            (),
            {
                "text": json.dumps(
                    {
                        "summary": "The results focus on gardening.",
                        "topics": ["gardening"],
                        "keywords": ["soil"],
                        "sentiment": "Neutral",
                        "trend_insights": ["Gardening appears repeatedly in this sample."],
                        "video_summaries": [
                            {"title": "Garden basics", "summary": "An introduction to gardening."}
                        ],
                    }
                )
            },
        )()
        with patch("services.gemini_analysis.genai.Client") as client_class:
            client_class.return_value.models.generate_content.return_value = response
            report = analyze_youtube_results(
                [{"title": "Garden basics", "description": "Tips for soil."}],
                "test-gemini-key",
            )

        self.assertEqual(report["summary"], "The results focus on gardening.")
        self.assertEqual(report["topics"], ["gardening"])
        self.assertEqual(report["analyzed_video_count"], 1)
        self.assertIn("sample only", report["scope_note"])
        prompt = client_class.return_value.models.generate_content.call_args.kwargs["contents"]
        self.assertIn("Tips for soil.", prompt)

    def test_rate_limit_has_a_clear_user_error(self):
        with patch("services.gemini_analysis.genai.Client") as client_class:
            client_class.return_value.models.generate_content.side_effect = APIError(
                429,
                {"message": "rate limited"},
            )
            with self.assertRaisesRegex(RuntimeError, "rate limited"):
                analyze_youtube_results([{"title": "A video"}], "test-gemini-key")


class APIConfigTests(unittest.TestCase):
    def test_environment_credentials_are_supported(self):
        with patch.dict(
            os.environ,
            {"YOUTUBE_API_KEY": "youtube-test-key", "GEMINI_API_KEY": "gemini-test-key"},
        ):
            config = get_api_config()

        self.assertTrue(config.youtube_configured)
        self.assertTrue(config.gemini_configured)


if __name__ == "__main__":
    unittest.main()
