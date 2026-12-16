"""Non-executable, bounded list extraction."""
import json
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import soupsieve

PATH = re.compile(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){0,7}")
CSS = re.compile(r"""[\w.#\[\]*=/"' >-]{1,150}""")


def validate_mapping(method, mapping):
    if method == "rss" and not mapping:
        return
    if method not in ("web_list", "json_list") or not isinstance(mapping, dict):
        raise ValueError("Unknown collector")
    if not {"items", "title", "link"} <= mapping.keys() <= {"items", "title", "link", "date"}:
        raise ValueError("Invalid mapping fields")
    for k, value in mapping.items():
        if method == "json_list":
            if k == "items" and value == "":
                continue
            if len(value) > 150 or not PATH.fullmatch(value) or "__" in value:
                raise ValueError("Invalid JSON field path")
        else:
            if not CSS.fullmatch(value):
                raise ValueError("Unsafe selector")
            soupsieve.compile(value)


def lookup(row, path):
    for part in path.split(".") if path else []:
        if isinstance(row, dict):
            row = row.get(part)
        elif isinstance(row, list) and part.isdigit() and int(part) < len(row):
            row = row[int(part)]
        else:
            return None
    return row


def parse_date(raw):
    if not raw:
        return ""
    try:
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            return datetime.fromtimestamp(raw / 1000 if raw > 10**12 else raw, timezone.utc).isoformat()
        try:
            date = datetime.fromisoformat(str(raw))
        except ValueError:
            date = parsedate_to_datetime(str(raw))
        if date.tzinfo is None:
            return str(raw) if re.fullmatch(r"\d{4}-\d\d-\d\d", str(raw)) else ""
        return date.astimezone(timezone.utc).isoformat()
    except (ValueError, TypeError, OverflowError, OSError):
        return ""


def extract(method, mapping, content, base):
    validate_mapping(method, mapping)
    if method == "json_list":
        rows = lookup(json.loads(content), mapping["items"])
        if not isinstance(rows, list):
            raise ValueError("Expected JSON array")
    else:
        soup = BeautifulSoup(content, "html.parser")
        rows = soup.select(mapping["items"], limit=100)
    for row in rows[:100]:
        fields = {}
        for k, path in mapping.items():
            if k == "items":
                continue
            if method == "json_list":
                fields[k] = lookup(row, path)
            else:
                node = row if path == "self" else row.select_one(path)
                if node:
                    fields[k] = (node.get("href") if k == "link" else
                                 node.get("datetime") or node.get_text(" ", strip=True))
        link, title = fields.get("link"), fields.get("title")
        if isinstance(title, str) and isinstance(link, str) and link.strip() and not link.strip().startswith("#"):
            try:
                absolute = urljoin(base, link.strip())
            except ValueError:
                continue
            yield {"title": title, "link": absolute, "published": parse_date(fields.get("date")),
                   "published_raw": str(fields.get("date") or "")[:100]}
