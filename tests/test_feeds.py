import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import fetch_feeds as rss


class FeedTests(unittest.TestCase):
    def test_selection(self):
        first, second = rss.FEEDS[:2]
        self.assertEqual(rss.enabled_feeds([
            second, first, dict(first, enabled=False), dict(second, method="manual")
        ]), [first, second])
        with self.assertRaises(ValueError):
            rss.enabled_feeds([dict(first, url="https://example.com/feed")])

    def test_urls(self):
        for url in ["http://openai.com/", "https://user@openai.com/",
                    "https://openai.com:8000/", "https://openai.com.example.org/"]:
            self.assertFalse(rss.valid_feed_url(url))
            with self.assertRaises(ValueError):
                rss.SafeRedirectHandler().redirect_request(None, None, 302, "", {}, url)
        for link in ["javascript:void(0)", "https://localhost/", "http://127.0.0.1/",
                     "https://example.com/a b", "https://x.internal/", "https://a@b.com/"]:
            self.assertFalse(rss.valid_article_link(link))

    def test_history(self):
        original = rss.load_history()
        with TemporaryDirectory() as folder:
            target = Path(folder) / "sample.json"
            target.write_bytes(rss.DATA_FILE.read_bytes())
            item = dict(next(iter(original.values())), link="https://example.org/fixture")
            with patch.object(rss, "DATA_FILE", target), patch.object(
                rss, "fetch_source", return_value=[item, item]
            ):
                rss.main()
                data = json.loads(target.read_text())
                self.assertEqual(len(rss.load_history()), len(original) + 1)
                self.assertEqual(data["active_sources"], len(rss.FEEDS))
                rss.validate_snapshot(data, original)
                for bad in [dict(data, active_sources=0), dict(data, total_sources=0),
                            dict(data, items=[item], total=1),
                            dict(data, items=[item, item], total=2)]:
                    with self.assertRaises(ValueError):
                        rss.validate_snapshot(bad, original)
                # An immediate run respects the interval. Simulate the next due run separately.
                with patch.object(rss,"fetch_source") as skipped:
                    rss.main()
                    skipped.assert_not_called()
                for row in data["source_status"]:
                    row["last_success"] = "2020-01-01T00:00:00+00:00"
                target.write_text(json.dumps(data))
                before = target.read_bytes()
                with patch.object(rss, "fetch_source", side_effect=ValueError("offline")):
                    with self.assertRaises(SystemExit):
                        rss.main()
                self.assertEqual(before, target.read_bytes())
