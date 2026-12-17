"""PR #4 only. Exercise the real collector without persisting sources or articles."""
import contextlib
import io
import json
import re
import socket
import ssl
import tempfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

from . import fetch_feeds as feeds
from .transport import PinnedHTTPS


class ParseFailure(Exception):
    pass


def diagnosis(exc, phase):
    if phase == "parse":
        return "parse:" + type(exc).__name__
    if isinstance(exc, socket.gaierror):
        return "DNS"
    if isinstance(exc, ssl.SSLError):
        return "TLS:" + type(exc).__name__
    if isinstance(exc, OSError):
        return f"network:{type(exc).__name__}:{exc.errno}"
    reason = str(exc)
    if re.fullmatch(r"HTTP [0-9]{3}", reason):
        return reason
    if reason in {"Non-public address", "Peer mismatch", "Disallowed source or redirect",
                  "No redirect target", "Redirect limit", "Unexpected encoding",
                  "Response too large", "Invalid response size", "No DNS answers"}:
        return "guard:" + reason
    return "protocol:" + type(exc).__name__


@contextlib.contextmanager
def trace(events):
    # Observe only after the original TLS and peer checks; never log URLs or payloads.
    original = PinnedHTTPS.getresponse

    def observed(connection):
        response = original(connection)
        events.append(str(response.status))
        return response

    with patch.object(PinnedHTTPS, "getresponse", observed):
        yield


def probe(source):
    sid = source["source_id"]
    statuses = []
    phase = "robots" if source["method"] != "rss" else "download"
    try:
        with trace(statuses):
            if phase == "robots":
                # One anonymous metadata-only check. Fail closed on unavailable rules.
                raw, _ = feeds.download_feed(urljoin(source["url"], "/robots.txt"))
                rules = RobotFileParser()
                rules.parse(raw.decode("utf-8-sig").splitlines())
                if not rules.can_fetch("GZQResearch/2.1", source["url"]):
                    print("CHECK", sid, "robots:disallowed")
                    return []
                phase = "download"
            if source["method"] == "rss":
                rows = feeds.fetch_source(source)
            else:
                body, final = feeds.download_feed(source["url"])
                phase = "parse"
                rows = feeds.parse_items(source, body, final)
    except Exception as exc:
        if exc.__cause__ is not None:
            exc = exc.__cause__
        if isinstance(exc, ParseFailure):
            phase, exc = "parse", exc.__cause__
        print("CHECK", sid, phase, diagnosis(exc, phase), statuses)
        return []
    assert rows and len({r["link"] for r in rows}) == len(rows)
    assert all(r["title"] and r["source_id"] == sid and r["collected_at"]
               and "published" in r and feeds.valid_article_link(r["link"]) for r in rows)
    print("CHECK", sid, "OK", len(rows), statuses)
    return rows


def main():
    sources = json.loads((feeds.ROOT / "sources.json").read_text())
    assert len(sources) == 50 and not any(s["enabled"] for s in sources[18:])
    assert len(feeds.FEEDS) == 12 and all(s["method"] == "rss" for s in feeds.FEEDS)
    original = feeds.DATA_FILE.read_bytes()
    previous = feeds.load_history()
    results = {}
    parse = feeds.parse_items

    def checked_parse(*args):
        try:
            return parse(*args)
        except Exception as exc:
            print("PARSE", args[0]["source_id"], type(exc).__name__)
            raise ParseFailure from exc

    with patch.object(feeds, "parse_items", checked_parse):
        for source in feeds.FEEDS:
            results[source["source_id"]] = probe(source)
    for sid in ("met", "devto"):
        probe(next(s for s in sources if s["source_id"] == sid and not s["enabled"]))
    successes = sum(bool(rows) for rows in results.values())
    print("RSS", successes, "/", len(results))
    assert successes, "No successful RSS responses"

    def replay(source):
        rows = results[source["source_id"]]
        if not rows:
            raise ValueError("Failed live probe")
        return rows

    # Replay exactly these responses through the real merge, without a second HTTP pass.
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "news.json"
        sample = json.loads(original)
        sample["source_status"] = []
        target.write_text(json.dumps(sample))
        with patch.object(feeds, "DATA_FILE", target), patch.object(feeds, "fetch_source", replay):
            with contextlib.redirect_stdout(io.StringIO()):
                feeds.main()
            after = feeds.load_history()
            snapshot = json.loads(target.read_text())
        feeds.validate_snapshot(snapshot, previous)
        links = [r["link"] for rows in results.values() for r in rows]
        assert after.keys() == previous.keys() | set(links)
        assert snapshot["active_sources"] == successes
        added = len(after) - len(previous)
        print("HISTORY", len(previous), "added", added, "duplicates", len(links)-added, "total", len(after))
    assert feeds.DATA_FILE.read_bytes() == original
    if successes != len(results):
        raise SystemExit("Incomplete RSS coverage; inspect CHECK and PARSE lines")


if __name__ == "__main__":
    main()
