import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import config
from core.browser import LoginRequired, browser_page, fetch_with_relogin

DEFAULT_SUBREDDITS = ["LocalLLaMA", "MachineLearning", "LLMDevs", "startups"]

MAX_PER_SUB = 15


def _fetch_sub(page, sub, known_ids):
    resp = page.context.request.get(
        f"https://www.reddit.com/r/{sub}/new.json?limit=50"
    )
    if resp.status == 403:
        raise LoginRequired(
            f"Reddit blocked r/{sub} (403). Opening a headed browser so the "
            "challenge can be solved; cookies are then reused headless."
        )
    if resp.status >= 400:
        raise RuntimeError(f"HTTP {resp.status} fetching r/{sub}")
    posts = []
    for child in resp.json()["data"]["children"]:
        d = child["data"]
        pid = d["id"]
        if pid in known_ids:
            continue
        text = d["title"]
        if d.get("selftext"):
            text += "\n\n" + d["selftext"][:1500]
        posts.append(
            {
                "id": pid,
                "author": f"u/{d['author']}",
                "text": text,
                "created_at": str(d.get("created_utc")),
                "url": "https://reddit.com" + d["permalink"],
                "subreddit": sub,
            }
        )
    return posts


def _subreddits():
    from core import store

    return store.get_sources("reddit") or DEFAULT_SUBREDDITS


def _fetch(known_ids, headless, max_total=30):
    subs = _subreddits()
    new_posts = []
    with browser_page(headless=headless) as page:
        page.goto(f"https://www.reddit.com/r/{subs[0]}/", timeout=60000)
        page.wait_for_timeout(5000)
        for sub in subs:
            try:
                posts = _fetch_sub(page, sub, known_ids)
            except Exception as e:
                print(f"Warning: r/{sub} failed: {e}", file=sys.stderr)
                continue
            new_posts.extend(posts[:MAX_PER_SUB])
    return new_posts[:max_total]


def fetch_new_posts(known_ids, max_total=30):
    return fetch_with_relogin(_fetch, known_ids)
