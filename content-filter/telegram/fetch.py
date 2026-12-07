import html
import re

import requests

from core import config

DEFAULT_CHANNELS = [
    "AIRevolutionX", "deeplearning_ai", "ai_ml_news",
    "artificialintelligencenews", "openai_news", "aiagents",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
}

MAX_PER_CHANNEL = 10


def _strip_html(fragment):
    fragment = re.sub(r"<br\s*/?>", "\n", fragment)
    text = re.sub(r"<[^>]+>", "", fragment)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _parse_channel_page(body, channel):
    posts = []
    chunks = body.split('<div class="tgme_widget_message ')
    for chunk in chunks[1:]:
        id_match = re.search(r'data-post="' + channel + r'/(\d+)"', chunk)
        if not id_match:
            continue
        time_match = re.search(r'<time datetime="([^"]+)"', chunk)
        text_match = re.search(
            r'tgme_widget_message_text[^>]*>(.*?)</div>', chunk, re.DOTALL
        )
        if not text_match:
            continue
        text = _strip_html(text_match.group(1))
        if not text:
            continue
        author_match = re.search(r'tgme_widget_message_from_author[^>]*>([^<]+)<', chunk)
        posts.append(
            {
                "id": id_match.group(1),
                "author": (
                    author_match.group(1).strip()
                    if author_match
                    else f"@{channel}"
                ),
                "text": text,
                "created_at": time_match.group(1) if time_match else "",
                "url": f"https://t.me/{channel}/{id_match.group(1)}",
            }
        )
    return posts


def _channels():
    from core import store

    return store.get_sources("telegram") or DEFAULT_CHANNELS


def fetch_new_posts(known_ids, max_total=40):
    new_posts = []
    for channel in _channels():
        try:
            resp = requests.get(
                f"https://t.me/s/{channel}", headers=HEADERS, timeout=30
            )
            if resp.status_code != 200:
                raise RuntimeError(f"HTTP {resp.status_code} (channel missing or private)")
            posts = _parse_channel_page(resp.text, channel)
        except Exception as e:
            print(f"Warning: t.me/{channel} failed: {e}")
            continue
        fresh = [p for p in posts if p["id"] not in known_ids]
        new_posts.extend(fresh[-MAX_PER_CHANNEL:])
    return new_posts[:max_total]
