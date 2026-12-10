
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

FEEDS = [
    {
        "name": "OpenAI",
        "url": "https://openai.com/news/rss.xml",
        "category": "模型更新"
    },
    {
        "name": "Google DeepMind",
        "url": "https://deepmind.google/blog/rss.xml",
        "category": "模型更新"
    },
    {
        "name": "Hugging Face",
        "url": "https://huggingface.co/blog/feed.xml",
        "category": "模型更新"
    },
    {
        "name": "NVIDIA",
        "url": "https://blogs.nvidia.com/feed/",
        "category": "芯片算力"
    },
    {
        "name": "Techmeme",
        "url": "https://www.techmeme.com/feed.xml",
        "category": "行业动态"
    },
    {
        "name": "TechCrunch",
        "url": "https://techcrunch.com/category/artificial-intelligence/feed/",
        "category": "产品应用"
    },
    {
        "name": "The Verge",
        "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
        "category": "产品应用"
    },
    {
        "name": "SemiAnalysis",
        "url": "https://newsletter.semianalysis.com/feed",
        "category": "芯片算力"
    }
]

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

    return {
        item["link"]: item
        for item in data.get("items", [])
        if item.get("link")
    }


# ====================================
# 05. Fetch one RSS source
# ====================================


def fetch_source(source):
    import time

    urls = [source["url"]]

    if source["name"] == "SemiAnalysis":
        urls.append("https://semianalysis.com/feed/")

    feed = None
    last_error = None

    for url in urls:
        for attempt in range(3):
            try:
                print(f"  Attempt {attempt + 1}/3: {url}")

                request = Request(
                    url,
                    headers={
                        "User-Agent": "GlobalTechIntelligence/1.2 RSS Reader",
                        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
                        "Accept-Encoding": "identity"
                    }
                )

                with urlopen(request, timeout=45) as response:
                    content = response.read()

                candidate = feedparser.parse(content)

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

    for entry in feed.entries[:MAX_ITEMS_PER_SOURCE]:

        title = unescape(
            entry.get("title", "")
        ).strip()

        link = entry.get("link", "").strip()

        if not title or not link:
            continue

        parsed_link = urlsplit(link)

        if parsed_link.scheme not in ("https", "http"):
            continue

        if not parsed_link.netloc:
            continue

        items.append({
            "title": title,
            "title_zh": "",
            "link": link,
            "source": source["name"],
            "category": classify(
                title,
                source["category"]
            ),
            "published": get_published(entry),
            "collected_at": now_utc()
        })

    if not items:
        raise RuntimeError("No valid articles found")

    return items


# ====================================
# 06. Fetch all sources
# ====================================

def main():

    print("=" * 50)
    print("GLOBAL TECH INTELLIGENCE")
    print("RSS collection started")
    print("=" * 50)

    history = load_history()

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
