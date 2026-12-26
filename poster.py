#!/usr/bin/env python3
"""
OtakuDown -> Discord poster  (free, no bot token needed)

Polls https://otakudown.com/feed/ and posts new articles to a Discord
webhook as rich embeds. Runs once per call, so schedule it (every 5-10
minutes) with Task Scheduler / cron / a free host.

Setup:
  1. In your Discord channel: Edit Channel -> Integrations -> Webhooks
     -> New Webhook. Copy the URL.
  2. Paste it below (or set DISCORD_WEBHOOK_URL env var).
  3. pip install requests feedparser
  4. Run:  python poster.py   (or schedule it)
"""

import json
import os
import time
import hashlib
import email.utils
import requests
import feedparser
from datetime import datetime, timezone

FEED_URL = "https://otakudown.com/feed/"

# Paste your webhook URL here, OR set it as an environment variable.
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "PASTE_YOUR_WEBHOOK_URL_HERE")

STATE_FILE = "seen.json"        # remembers which articles were already posted
POLL_INTERVAL = 300            # seconds (used only in continuous mode)
POST_DELAY = 2.0               # seconds between posts (avoid Discord rate limit)

# Colors per OtakuDown category (Discord uses decimal, not hex)
CATEGORY_COLORS = {
    "Manga Sites":    0xE74C3C,  # red
    "Streaming Sites":0x3498DB,  # blue
    "Apps":           0x9B59B6,  # purple
    "Legal":          0xF1C40F,  # yellow
    "Anti-Piracy":    0xE67E22,  # orange
    "Licensing":      0x1ABC9C,  # teal
    "Publishers":     0x2ECC71,  # green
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
        json.dump(sorted(seen), f)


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
    """Return an ISO-8601 UTC timestamp Discord accepts, or None."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            dt = datetime(*parsed[:6], tzinfo=timezone.utc)
            return dt.isoformat()
        except Exception:
            pass
    raw = entry.get("published") or entry.get("updated")
    if raw:
        try:
            dt = email.utils.parsedate_to_datetime(raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.isoformat()
        except Exception:
            pass
    return None


def build_embed(entry):
    cat = category_of(entry)
    summary = entry.get("summary", "") or ""
    if len(summary) > 400:
        summary = summary[:400].rstrip() + "\u2026"
    embed = {
        "title": entry.get("title", "Untitled"),
        "url": entry.get("link", ""),
        "description": summary,
        "color": CATEGORY_COLORS.get(cat, 0x95A5A6),
        "footer": {"text": f"OtakuDown \u00b7 {cat}".strip(" \u00b7")},
    }
    ts = iso_timestamp(entry)
    if ts:
        embed["timestamp"] = ts
    return embed


def send(embed):
    r = requests.post(WEBHOOK_URL, json={"embeds": [embed]}, timeout=15)
    r.raise_for_status()


def post_once():
    seen = load_seen()
    feed = feedparser.parse(FEED_URL)
    new = []
    for entry in feed.entries:
        aid = article_id(entry)
        if aid not in seen:
            new.append((aid, entry))

    # Post oldest first so the channel reads in order
    new.reverse()
    for aid, entry in new:
        try:
            send(build_embed(entry))
            seen.add(aid)
            print("Posted:", entry.get("title"))
        except Exception as e:
            print("Failed:", entry.get("title"), "->", e)
        time.sleep(POST_DELAY)   # stay under Discord's webhook rate limit
    save_seen(seen)


if __name__ == "__main__":
    # Run ONE check (best for Task Scheduler / cron / free hosts).
    post_once()

    # Want it to loop forever instead? Comment the line above and
    # uncomment these:
    # import time
    # while True:
    #     post_once()
    #     time.sleep(POLL_INTERVAL)
