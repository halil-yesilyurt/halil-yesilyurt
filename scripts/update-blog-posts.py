"""Update only the profile README's latest published articles."""
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

FEED_URL = "https://halilyesilyurt.com/rss.xml"
README_PATH = Path(__file__).resolve().parents[1] / "README.md"
START = "<!--BLOG-START-->"
END = "<!--BLOG-END-->"
MAX_POSTS = 5
MAX_FEED_BYTES = 2 * 1024 * 1024


def parse_posts(data, now=None):
    if len(data) > MAX_FEED_BYTES:
        raise ValueError("RSS feed exceeds size limit.")
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("Unexpected XML declaration.")
    root = ET.fromstring(data)
    posts = []
    seen = set()
    now = now or datetime.now(timezone.utc)
    for item in root.findall("./channel/item"):
        title = " ".join((item.findtext("title") or "").split())
        link = (item.findtext("link") or "").strip()
        published = item.findtext("pubDate")
        if not title or not link or not published:
            continue
        url = urlsplit(link)
        if (
            url.scheme != "https"
            or url.netloc not in {"halilyesilyurt.com", "www.halilyesilyurt.com"}
            or not re.fullmatch(r"/blog/[a-zA-Z0-9][a-zA-Z0-9-]*/?", url.path)
            or url.query or url.fragment
        ):
            continue
        canonical = "https://halilyesilyurt.com" + url.path.rstrip("/")
        if canonical in seen:
            continue
        try:
            date = parsedate_to_datetime(published)
        except (ValueError, TypeError, OverflowError):
            continue
        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)
        if date > now:
            continue
        seen.add(canonical)
        title = re.sub(r"([\\\[\]*_`<>])", r"\\\1", title)
        posts.append((date, canonical, f"- [{title}]({canonical})"))
    posts.sort(key=lambda post: (post[0], post[1]), reverse=True)
    if len(posts) < MAX_POSTS:
        raise ValueError("Not enough valid published articles.")
    return [post[2] for post in posts[:MAX_POSTS]]


def fetch_posts():
    request = Request(FEED_URL, headers={"User-Agent": "HalilProfileRSS/1.0"})
    with urlopen(request, timeout=20) as response:
        final = urlsplit(response.geturl())
        if final.scheme != "https" or final.netloc not in {"halilyesilyurt.com", "www.halilyesilyurt.com"}:
            raise ValueError("Unexpected RSS redirect.")
        return parse_posts(response.read(MAX_FEED_BYTES + 1))


def render_readme(original, posts):
    if original.count(START) != 1 or original.count(END) != 1:
        raise ValueError("Invalid README blog markers.")
    before, remainder = original.split(START)
    if END not in remainder:
        raise ValueError("Invalid README blog marker order.")
    _, after = remainder.split(END)
    return before + START + "\n" + "\n".join(posts) + "\n" + END + after


def main():
    original = README_PATH.read_bytes().decode("utf-8")
    updated = render_readme(original, fetch_posts())
    if updated == original:
        print("Blog posts are already up to date.")
        return
    README_PATH.write_bytes(updated.encode("utf-8"))
    print("README blog posts updated.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Blog update failed: {error}", file=sys.stderr)
        sys.exit(1)
