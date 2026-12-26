#!/usr/bin/env python3
"""
OtakuDown -> Discord poster (free, no bot token needed).

Polls https://otakudown.com/feed/ and posts new articles to a Discord
webhook as rich embeds. Run once per call (GitHub Actions does this
every 5 minutes).
"""

import json
import os
import time
import hashlib
import email.utils
from datetime import datetime, timezone

import requests
import feedparser

FEED_URL = "https://otakudown.com/feed/"
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")

STATE_FILE = "seen.json"    # remembers which articles were already posted
POST_DELAY = 2.0            # seconds between posts (avoid Discord rate limit)
MAX_RETRIES = 5             # retries for a single post when rate limited

CATEGORY_COLORS = {
    "Manga Sites":     0xE74C3C,
    "Streaming Sites": 0x3498DB,
    "Apps":            0x9B59B6,
    "Legal":           0xF1C40F,
    "Anti-Piracy":     0xE67E22,
    "Licensing":       0x1ABC9C,
    "Publishers":      0x2ECC71,
}


def load_seen():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE) as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()


def save_seen(seen):
    with open(STATE_FILE, "w") as f:
        json.dump(sorted(seen), f, indent=1)


def article_id(entry):
    if entry.get("link"):
        return entry["link"]
    if entry.get("id"):
        return entry["id"]
    return hashlib.sha256(entry.get("title", "").encode()).hexdigest()


def category_of(entry):
    tags = entry.get("tags", [])
    return tags[0].get("term", "") if tags else ""


def iso_timestamp(entry):
    """ISO-8601 UTC timestamp (what Discord requires), or None."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            return datetime(*parsed[:6], tzinfo=timezone.utc).isoformat()
        except Exception:
            pass
    raw = entry.get("published") or entry.get("updated")
    if raw:
        try:
            dt = email.utils.parsedate_to_datetime(raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat()
        except Exception:
            pass
    return None


def all_tags(entry):
    return [t.get("term", "") for t in entry.get("tags", []) if t.get("term")]


def image_of(entry):
    media = entry.get("media_content") or []
    if media and media[0].get("url", "").startswith("http"):
        return media[0]["url"]
    for enc in entry.get("enclosures", []) or []:
        if str(enc.get("type", "")).startswith("image") and enc.get("href"):
            return enc["href"]
    return None


def build_embed(entry):
    cat = category_of(entry)
    tags = all_tags(entry)
    title = (entry.get("title") or "Untitled")[:256]
    link = entry.get("link") or ""
    summary = (entry.get("summary") or "").strip()
    if len(summary) > 400:
        summary = summary[:400].rstrip() + "\u2026"

    # Only include fields that have real values (Discord rejects some blanks)
    embed = {
        "author": {"name": "OtakuDown", "url": "https://otakudown.com/"},
        "title": title,
        "color": CATEGORY_COLORS.get(cat, 0x95A5A6),
        "footer": {"text": "OtakuDown \u00b7 " + ", ".join(tags) if tags else "OtakuDown"},
    }
    if link.startswith("http"):
        embed["url"] = link
    if summary:
        embed["description"] = summary

    # Discord renders <t:UNIX:F> in the viewer's own timezone and
    # <t:UNIX:R> as "4 days ago", so the date looks native to each reader.
    ts = iso_timestamp(entry)
    if ts:
        unix = int(datetime.fromisoformat(ts).timestamp())
        embed["fields"] = [{
            "name": "Published",
            "value": f"<t:{unix}:F> (<t:{unix}:R>)",
            "inline": False,
        }]
        embed["timestamp"] = ts

    img = image_of(entry)
    if img:
        embed["image"] = {"url": img}
    return embed


def send(embed):
    """Post one embed. Waits and retries on 429; raises on other errors."""
    for attempt in range(1, MAX_RETRIES + 1):
        r = requests.post(WEBHOOK_URL, json={"embeds": [embed]}, timeout=15)
        if r.status_code == 429:
            try:
                wait = float(r.json().get("retry_after", 5))
            except Exception:
                wait = 5.0
            print(f"  rate limited, waiting {wait:.1f}s (try {attempt})")
            time.sleep(wait + 0.5)
            continue
        if r.status_code >= 400:
            # Show Discord's reason so we can see exactly what it rejected
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        return
    raise RuntimeError("gave up after repeated rate limits")


def post_once():
    if not WEBHOOK_URL:
        raise SystemExit("DISCORD_WEBHOOK_URL is not set")

    seen = load_seen()
    feed = feedparser.parse(FEED_URL)
    new = [(article_id(e), e) for e in feed.entries if article_id(e) not in seen]

    print(f"Feed has {len(feed.entries)} items, {len(new)} new")
    new.reverse()  # oldest first so the channel reads in order

    for aid, entry in new:
        try:
            send(build_embed(entry))
            seen.add(aid)
            save_seen(seen)  # save after every success so nothing is re-posted
            print("Posted:", entry.get("title"))
        except Exception as e:
            print("Failed:", entry.get("title"), "->", e)
        time.sleep(POST_DELAY)

    save_seen(seen)


if __name__ == "__main__":
    post_once()
