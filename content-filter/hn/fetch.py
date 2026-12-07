import re
from urllib.parse import urlparse

import requests

from core import config

STORIES_URL = "https://hacker-news.firebaseio.com/v0/topstories.json"
ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{}.json"

MAX_POSTS = 30


def _fetch_item(session, item_id):
    resp = session.get(ITEM_URL.format(item_id), timeout=30)
    resp.raise_for_status()
    return resp.json()


def fetch_new_posts(known_ids, max_total=MAX_POSTS):
    new_posts = []
    session = requests.Session()
    resp = session.get(STORIES_URL, timeout=30)
    resp.raise_for_status()
    for item_id in resp.json():
        if len(new_posts) >= max_total:
            break
        if str(item_id) in known_ids:
            continue
        try:
            d = _fetch_item(session, item_id)
        except Exception as e:
            print(f"Warning: item {item_id} failed: {e}")
            continue
        if not d or d.get("type") != "story":
            continue
        title = d.get("title", "")
        text = d.get("text", "")
        url = d.get("url", "")
        if url:
            domain = urlparse(url).netloc.removeprefix("www.")
            body = f"{title}\n(links to {domain})"
        else:
            body = title
        if text:
            body += "\n\n" + re.sub("<[^>]+>", "", text)[:1200]
        new_posts.append(
            {
                "id": str(item_id),
                "author": d.get("by", ""),
                "text": body,
                "created_at": str(d.get("time")),
                "url": url or f"https://news.ycombinator.com/item?id={item_id}",
                "points": d.get("score", 0),
                "num_comments": d.get("descendants", 0),
            }
        )
    return new_posts
