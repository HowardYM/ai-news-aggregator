
import feedparser
import json
import calendar

from datetime import datetime, timezone
from pathlib import Path
from io import BytesIO
import hashlib
import gzip
if __package__:
    from . import transport, listings
else:
    import transport, listings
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

from urllib.request import HTTPRedirectHandler

MAX_FEED_BYTES = 10 * 1024 * 1024
MAX_TITLE_LENGTH = 1000
MAX_LINK_LENGTH = 4096
REQUEST_TIMEOUT = 45

ALLOWED_FEED_HOSTS = {
    "www.metmuseum.org",
    "hn.algolia.com",
    "dev.to",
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
        if not isinstance(url, str) or len(url) > 4096 or "\\" in url or any(
                c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url):
            return False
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


# Only the unchanged V2 RSS endpoints inherit existing operational approval.
V2_ENDPOINTS = {
    "openai": ('https://openai.com/news/rss.xml', None),
    "deepmind": ('https://deepmind.google/blog/rss.xml', None),
    "huggingface": ('https://huggingface.co/blog/feed.xml', None),
    "nvidia": ('https://blogs.nvidia.com/feed/', None),
    "techmeme": ('https://www.techmeme.com/feed.xml', None),
    "techcrunch-ai": ('https://techcrunch.com/category/artificial-intelligence/feed/', None),
    "verge": ('https://www.theverge.com/rss/ai-artificial-intelligence/index.xml', None),
    "semianalysis": ('https://newsletter.semianalysis.com/feed', 'https://semianalysis.com/feed/'),
    "tc-startups": ('https://techcrunch.com/category/startups/feed/', None),
    "producthunt": ('https://www.producthunt.com/feed', None),
    "designboom": ('https://www.designboom.com/feed/', None),
    "trendwatching": ('https://www.trendwatching.com/innovations/rss.xml', None),
}


def enabled_feeds(sources):
    feeds = []
    names = set()
    ids = set()
    for source in sources:
        if source["enabled"] is not True or source["method"] == "manual":
            continue
        sid = source["source_id"]
        if (not sid or sid in ids or source.get("approved") is not True
                or not isinstance(source["interval_minutes"], int) or source["interval_minutes"] < 1):
            raise ValueError("Duplicate ID, invalid interval or missing permission")
        inherited = (source.get("legacy") is True and source["method"] == "rss"
                     and V2_ENDPOINTS.get(sid) == (source["url"], source.get("fallback")))
        if not inherited and (source["audit"]["verified"] is not True
                or source.get("fallback") is not None
                or source["audit"].get("verified_url") != source["url"]
                or not str(source.get("license_reference") or "").strip()):
            raise ValueError("Verify the exact endpoint and document permission before enabling")
        ids.add(sid)
        listings.validate_mapping(source["method"], source.get("mapping"))
        if source["name"] in names or not valid_feed_url(source["url"]):
            raise ValueError(f"Invalid or duplicate feed: {source['name']}")
        if "fallback" in source and not valid_feed_url(source["fallback"]):
            raise ValueError("Invalid fallback URL")
        names.add(source["name"])
        feeds.append(source)
    if not feeds:
        raise ValueError("No enabled sources")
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

        if parsed.port not in (None, 443 if parsed.scheme == "https" else 80):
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
    return transport.download(url, valid_feed_url, REQUEST_TIMEOUT)


def parse_items(source, content, final_url):
    if content.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=BytesIO(content)) as stream:
            content = stream.read(transport.LIMIT + 1)
    if len(content) > transport.LIMIT:
        raise ValueError("Listing too large")
    method = source["method"]
    if method == "rss":
        feed = feedparser.parse(BytesIO(content), response_headers={"content-location": final_url})
        entries = feed.entries
    else:
        entries = listings.extract(method, source["mapping"], content, final_url)
    items = {}
    collected = datetime.now(timezone.utc)
    for entry in entries:
        title = " ".join(unescape(str(entry.get("title") or "")).split())[:MAX_TITLE_LENGTH]
        link = str(entry.get("link") or "").strip()
        if not title or not valid_article_link(link) or link in items:
            continue
        raw = entry.get("published_raw", entry.get("published") or entry.get("updated") or "")
        try:
            published = get_published(entry) if method == "rss" else entry["published"]
            timeline = "unknown"
            if published:
                age = (collected - datetime.fromisoformat(published).replace(tzinfo=timezone.utc)).total_seconds()
                timeline = "backfill" if age > 48 * 3600 else "future" if age < 0 else "recent"
        except (ValueError, OverflowError, OSError):
            published, timeline = "", "unknown"
        items[link] = dict(
            title=title, title_zh="", link=link, source=source["name"], source_id=source["source_id"],
            category=classify(title, source["category"]), published=published,
            published_raw=str(raw)[:100], collected_at=collected.isoformat(), timeline=timeline,
            title_hash=hashlib.sha256(title.casefold().encode()).hexdigest()
        )
        if len(items) == MAX_ITEMS_PER_SOURCE:
            break
    if not items:
        raise ValueError("No valid articles")
    return list(items.values())


def fetch_source(source):
    for url in [source["url"]] + ([source["fallback"]] if source.get("fallback") else []):
        for attempt in range(3):
            try:
                return parse_items(source, *download_feed(url))
            except Exception as error:
                last_error = error
                print(f"Attempt {attempt+1}: {type(error).__name__}")
                if attempt < 2:
                    time.sleep(3 * (attempt + 1))
    raise RuntimeError("Collection failed") from last_error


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
            or any(row["status"] not in ("success", "failed", "skipped") for row in statuses)
            or not 1 <= data["active_sources"] == sum(
                row["status"] == "success" for row in statuses
            ) <= len(FEEDS)):
        raise ValueError("Source status does not match enabled configuration")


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

    old_status = {}
    if DATA_FILE.exists():
        snapshot = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        old_status = {row.get("source_id"): row for row in snapshot.get("source_status", [])}

    for source in FEEDS:
        name = source["name"]
        sid = source["source_id"]
        last = old_status.get(sid, {}).get("last_success")
        if last and (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds() < source["interval_minutes"] * 60:
            source_status.append(dict(name=name, source_id=sid, status="skipped", count=0, last_success=last))
            continue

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
                "source_id": sid, "last_success": now_utc(), "checked_at": now_utc(),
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
                "source_id": sid, "last_success": last, "checked_at": now_utc(),
                "status": "failed",
                "count": 0
            })

            print(f"[FAILED] {name}: {error}")

    if all(r["status"] == "skipped" for r in source_status):
        print("No sources due")
        return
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
