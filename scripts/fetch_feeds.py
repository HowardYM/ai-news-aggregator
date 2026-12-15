
import feedparser
import json
import calendar

from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from html import unescape

# ====================================
# 01. RSS information sources
# ====================================

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "public" / "data" / "news.json"

MAX_ITEMS_PER_SOURCE = 20


# ====================================
# 02. Time processing
# ====================================

def now_utc():
    return datetime.now(timezone.utc).isoformat()


def get_published(entry):
    parsed = (
        entry.get("published_parsed")
        or entry.get("updated_parsed")
    )

    if parsed:
        return datetime.fromtimestamp(
            calendar.timegm(parsed),
            tz=timezone.utc
        ).isoformat()

    return ""


# ====================================
# 03. News classification
# ====================================

def classify(title, default):
    text = title.lower()

    rules = [
        ("政策监管", [
            "regulation", "regulatory", "legislation",
            "ai act", "antitrust", "government policy"
        ]),
        ("芯片算力", [
            "gpu", "chip", "semiconductor",
            "data center", "compute"
        ]),
        ("模型更新", [
            "language model", "new model",
            "model release", "foundation model"
        ])
    ]

    for category, words in rules:
        if any(word in text for word in words):
            return category

    return default


# ====================================
# 04. Load historical news
# ====================================

def load_history():
    if not DATA_FILE.exists():
        return {}

    with DATA_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)

    history = {item["link"]: item for item in data["items"]}
    if len(history) != len(data["items"]) or len(history) != data["total"]:
        raise ValueError("Refusing to overwrite inconsistent history")
    return history


# ====================================
# 05. Fetch one RSS source
# ====================================



# ====================================
# RSS security configuration
# ====================================

import time
import ipaddress

from urllib.request import (
    HTTPRedirectHandler,
    build_opener
)

MAX_FEED_BYTES = 10 * 1024 * 1024
MAX_TITLE_LENGTH = 1000
MAX_LINK_LENGTH = 4096
REQUEST_TIMEOUT = 45

ALLOWED_FEED_HOSTS = {
    "www.producthunt.com",
    "www.designboom.com",
    "www.trendwatching.com",
    "openai.com",
    "www.openai.com",
    "deepmind.google",
    "www.deepmind.google",
    "huggingface.co",
    "www.huggingface.co",
    "blogs.nvidia.com",
    "techmeme.com",
    "www.techmeme.com",
    "techcrunch.com",
    "www.techcrunch.com",
    "theverge.com",
    "www.theverge.com",
    "newsletter.semianalysis.com",
    "semianalysis.com",
    "www.semianalysis.com"
}


# ====================================
# Validate RSS request URLs
# ====================================

def valid_feed_url(url):
    try:
        parsed = urlsplit(url)

        return (
            parsed.scheme == "https"
            and parsed.hostname in ALLOWED_FEED_HOSTS
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
        )

    except ValueError:
        return False


def enabled_feeds(sources):
    feeds = []
    names = set()
    for source in sources:
        if source["enabled"] is not True or source["method"] != "rss":
            continue
        if source["name"] in names or not valid_feed_url(source["url"]):
            raise ValueError(f"Invalid or duplicate feed: {source['name']}")
        if "fallback" in source and not valid_feed_url(source["fallback"]):
            raise ValueError("Invalid fallback URL")
        names.add(source["name"])
        feeds.append(source)
    if not feeds:
        raise ValueError("No enabled RSS sources")
    return sorted(feeds, key=lambda source: source["priority"])


FEEDS = enabled_feeds(json.loads((ROOT / "sources.json").read_text(encoding="utf-8")))


class SafeRedirectHandler(HTTPRedirectHandler):

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):

        if not valid_feed_url(newurl):
            raise ValueError("Unsafe RSS redirect blocked")

        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )


# ====================================
# Validate article links
# ====================================

def valid_article_link(link):

    if not link or len(link) > MAX_LINK_LENGTH:
        return False

    if "\\" in link:
        return False

    if any(
        c.isspace() or ord(c) < 32 or ord(c) == 127
        for c in link
    ):
        return False

    try:
        parsed = urlsplit(link)

        if parsed.scheme not in ("https", "http"):
            return False

        if parsed.username is not None:
            return False

        if parsed.password is not None:
            return False

        host = (parsed.hostname or "").lower().rstrip(".")

        if not host or "%" in host:
            return False

        if parsed.port not in (None, 80, 443):
            return False

        if host == "localhost":
            return False

        if host.endswith((
            ".localhost",
            ".local",
            ".internal",
            ".lan",
            ".home.arpa"
        )):
            return False

        try:
            ipaddress.ip_address(host)

            # Article links should use public domain names.
            return False

        except ValueError:
            pass

        if "." not in host:
            return False

        if host.split(".")[-1].isdigit():
            return False

        return True

    except ValueError:
        return False


# ====================================
# Download RSS with a size limit
# ====================================

def download_feed(url):

    if not valid_feed_url(url):
        raise ValueError("RSS URL is not allowed")

    opener = build_opener(SafeRedirectHandler())

    request = Request(
        url,
        headers={
            "User-Agent":
                "GlobalTechIntelligence/2.0-alpha.1 RSS Reader",
            "Accept":
                "application/rss+xml, application/atom+xml, "
                "application/xml, text/xml, */*",
            "Accept-Encoding": "identity"
        }
    )

    with opener.open(
        request,
        timeout=REQUEST_TIMEOUT
    ) as response:

        final_url = response.geturl()

        if not valid_feed_url(final_url):
            raise ValueError("Unsafe final RSS URL")

        encoding = response.headers.get(
            "Content-Encoding", "identity"
        ).lower().strip()

        if encoding not in ("", "identity"):
            raise ValueError("Unexpected content encoding")

        declared_size = response.headers.get(
            "Content-Length"
        )

        if declared_size is not None:
            declared_size = int(declared_size)

            if declared_size < 0:
                raise ValueError("Invalid content length")

            if declared_size > MAX_FEED_BYTES:
                raise ValueError("RSS file exceeds size limit")

        content = response.read(MAX_FEED_BYTES + 1)

        if len(content) > MAX_FEED_BYTES:
            raise ValueError("RSS download exceeds 10 MiB")

        if (
            declared_size is not None
            and not response.headers.get("Transfer-Encoding")
            and len(content) != declared_size
        ):
            raise ValueError("Incomplete RSS download")

    return content, final_url


# ====================================
# Fetch one RSS source
# ====================================

def fetch_source(source):

    urls = [source["url"]]

    if source.get("fallback"):
        urls.append(source["fallback"])

    feed = None
    last_error = None

    for url in urls:

        for attempt in range(3):

            try:

                print(f"  Attempt {attempt + 1}/3: {url}")

                content, final_url = download_feed(url)

                candidate = feedparser.parse(
                    content,
                    response_headers={
                        "content-location": final_url
                    }
                )

                if not candidate.entries:
                    raise RuntimeError("No RSS entries found")

                feed = candidate
                break

            except Exception as error:

                last_error = error

                print(f"  [RETRY] {error}")

                if attempt < 2:
                    time.sleep(3 * (attempt + 1))

        if feed is not None:
            break

    if feed is None:
        raise RuntimeError(str(last_error))

    items = []
    skipped = 0

    for entry in feed.entries[:MAX_ITEMS_PER_SOURCE]:

        title = unescape(
            str(entry.get("title", ""))
        )

        title = " ".join(title.split())

        link = str(entry.get("link", "")).strip()

        if not title:
            skipped += 1
            continue

        if not valid_article_link(link):
            skipped += 1
            continue

        title = title[:MAX_TITLE_LENGTH]

        try:
            published = get_published(entry)

        except (ValueError, OverflowError, OSError):
            published = ""

        items.append({
            "title": title,
            "title_zh": "",
            "link": link,
            "source": source["name"],
            "category": classify(
                title,
                source["category"]
            ),
            "published": published,
            "collected_at": now_utc()
        })

    if skipped:
        print(f"  [SECURITY] Skipped entries: {skipped}")

    if not items:
        raise RuntimeError("No valid articles found")

    return items




# ====================================
# 06. Fetch all sources
# ====================================

def validate_snapshot(data, previous):
    items = data["items"]
    links = [item["link"] for item in items]
    if not items or data["total"] != len(items) or len(set(links)) != len(items):
        raise ValueError("Empty, miscounted or duplicate articles")
    if not all(map(valid_article_link, links)):
        raise ValueError("Invalid article link")
    current = {item["link"]: item for item in items}
    if any(current.get(key) != value for key, value in previous.items()):
        raise ValueError("Historical article changed or missing")
    statuses = data["source_status"]
    if (data["total_sources"] != len(FEEDS)
            or sorted(row["name"] for row in statuses) != sorted(f["name"] for f in FEEDS)
            or any(row["status"] not in ("success", "failed") for row in statuses)
            or not 1 <= data["active_sources"] == sum(
                row["status"] == "success" for row in statuses
            ) <= len(FEEDS)):
        raise ValueError("Source status does not match enabled RSS configuration")


def main():

    print("=" * 50)
    print("GLOBAL TECH INTELLIGENCE")
    print("RSS collection started")
    print("=" * 50)

    history = load_history()

    previous = history.copy()
    old_count = len(history)
    success_count = 0
    source_status = []

    for source in FEEDS:

        name = source["name"]

        print(f"\nFetching: {name}")

        try:
            items = fetch_source(source)

            for item in items:
                link = item["link"]

                if link not in history:
                    history[link] = item

            success_count += 1

            source_status.append({
                "name": name,
                "status": "success",
                "count": len(items)
            })

            print(
                f"[OK] {name}: "
                f"{len(items)} articles"
            )

        except Exception as error:

            source_status.append({
                "name": name,
                "status": "failed",
                "count": 0
            })

            print(f"[FAILED] {name}: {error}")

    if success_count == 0:
        print("\nAll sources failed.")
        print("Existing news data is unchanged.")
        raise SystemExit(1)

    items = sorted(
        history.values(),
        key=lambda item: (
            item.get("published") or "",
            item.get("collected_at") or ""
        ),
        reverse=True
    )

    result = {
        "updated_at": now_utc(),
        "total": len(items),
        "new_count": len(items) - old_count,
        "active_sources": success_count,
        "total_sources": len(FEEDS),
        "source_status": source_status,
        "items": items
    }

    validate_snapshot(result, previous)
    DATA_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temp_file = DATA_FILE.with_suffix(".tmp")

    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2
        )

    temp_file.replace(DATA_FILE)

    print("\n" + "=" * 50)
    print("COLLECTION COMPLETE")
    print(f"Active sources: {success_count}/{len(FEEDS)}")
    print(f"New articles: {result['new_count']}")
    print(f"Total articles: {len(items)}")
    print("Saved: public/data/news.json")
    print("=" * 50)


if __name__ == "__main__":
    main()
