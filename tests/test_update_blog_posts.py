import importlib.util
import unittest
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

spec = importlib.util.spec_from_file_location(
    "update_blog_posts", Path(__file__).resolve().parents[1] / "scripts" / "update-blog-posts.py"
)
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)


def item(title, slug, day, host="halilyesilyurt.com"):
    return (
        f"<item><title>{escape(title)}</title>"
        f"<link>https://{host}/blog/{slug}</link>"
        f"<pubDate>{day:02d} Dec 2026 10:00:00 GMT</pubDate></item>"
    )


def feed(*items):
    return ("<rss version='2.0'><channel>" + "".join(items) + "</channel></rss>").encode()


class BlogUpdaterTests(unittest.TestCase):
    now = datetime(2026, 12, 7, tzinfo=timezone.utc)

    def test_sort_filter_deduplicate_and_escape(self):
        entries = [item(f"Article {i}", f"article-{i}", i) for i in range(1, 7)]
        entries += [
            item("Future", "future", 8),
            item("External", "external", 6, "example.org"),
            item("Duplicate", "article-6", 6, "www.halilyesilyurt.com"),
            item("A [title]", "escaped", 6),
        ]
        posts = updater.parse_posts(feed(*entries), self.now)
        self.assertEqual(len(posts), 5)
        self.assertIn(r"A \[title\]", posts[0])
        self.assertTrue(posts[1].endswith("/article-6)"))
        self.assertFalse(any("Future" in p or "External" in p or "Duplicate" in p for p in posts))

    def test_invalid_feed_fails(self):
        for data in (b"<rss>", b"<!DOCTYPE rss><rss/>", feed(item("One", "one", 1))):
            with self.subTest(data=data), self.assertRaises(Exception):
                updater.parse_posts(data, self.now)

    def test_render_preserves_other_sections_and_is_idempotent(self):
        original = "Intro\n<img src='counter'/>\n<!--BLOG-START-->\nold\n<!--BLOG-END-->\nFooter\n"
        posts = ["- [New](https://halilyesilyurt.com/blog/new)"]
        updated = updater.render_readme(original, posts)
        self.assertEqual(updated, original.replace("\nold\n", "\n" + posts[0] + "\n"))
        self.assertEqual(updater.render_readme(updated, posts), updated)

    def test_invalid_markers_fail(self):
        for original in ("none", "<!--BLOG-END--><!--BLOG-START-->", "<!--BLOG-START-->" * 2 + "<!--BLOG-END-->"):
            with self.subTest(original=original), self.assertRaises(ValueError):
                updater.render_readme(original, [])


if __name__ == "__main__":
    unittest.main()
