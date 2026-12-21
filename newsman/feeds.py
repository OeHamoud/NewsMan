import re
from datetime import datetime, timezone
from html import unescape

import feedparser

from . import db


def clean_text(value, limit=None):
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", value)
    text = unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rstrip() + "..."
    return text


def fetch_feed(url):
    parsed = feedparser.parse(url)
    if parsed.bozo and not parsed.entries:
        raise RuntimeError(str(parsed.bozo_exception))
    return parsed


def entry_datetime(entry):
    st = entry.get("published_parsed") or entry.get("updated_parsed")
    if not st:
        return None
    return datetime(*st[:6], tzinfo=timezone.utc)


def entry_content(entry):
    content = ""
    if entry.get("content"):
        content = entry["content"][0].get("value", "")
    return content or entry.get("summary", "") or ""


def extract_today_entries(parsed, today):
    entries = []
    for entry in parsed.entries:
        link = (entry.get("link") or "").strip()
        dt = entry_datetime(entry)
        if not link or dt is None:
            continue
        if dt.astimezone().date() != today:
            continue
        entries.append((dt, entry, link))
    entries.sort(key=lambda item: item[0], reverse=True)
    return entries


def collect_feed_articles(conn, feed, source_title, parsed, today, max_per_feed, seen_urls, run_id):
    selected = []
    count = 0
    for dt, entry, link in extract_today_entries(parsed, today):
        if count >= max_per_feed:
            break
        if link in seen_urls:
            continue
        entry_title = clean_text(entry.get("title") or "") or link
        entry_summary = clean_text(entry_content(entry))
        article_id = db.store_article(
            conn, feed["id"], link, entry_title, entry_summary, dt.isoformat()
        )
        if db.article_is_summarized(conn, article_id):
            continue
        seen_urls.add(link)
        count += 1
        selected.append(
            {
                "id": article_id,
                "title": entry_title,
                "url": link,
                "source": source_title,
                "published": dt.astimezone().isoformat(timespec="minutes"),
                "content": clean_text(entry_content(entry), 1500),
            }
        )
    conn.commit()
    db.log(conn, f"Feed {source_title}: {count} new article(s) from today selected", run_id=run_id)
    return selected
