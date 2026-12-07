import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.browser import LoginRequired, browser_page, fetch_with_relogin

MAX_PER_CHANNEL = 40
SCROLLS_PER_CHANNEL = 3


def _channel_urls():
    from core import store

    urls = store.get_sources("discord")
    if urls:
        return urls
    return [
        u.strip()
        for u in os.environ.get("DISCORD_CHANNEL_URLS", "").split(",")
        if u.strip()
    ]


def _require_login_message():
    return (
        "Not logged in to Discord in the shared browser profile. Run once headed "
        "(no CF_HEADLESS) and log in manually; the profile is reused afterwards."
    )


def _extract_messages(page):
    items = page.query_selector_all('li[id^="chat-messages-"]')
    posts = []
    current_author = ""
    for li in items:
        msg_el = li.query_selector('[id^="message-content"]')
        if msg_el is None:
            continue
        msg_id = (li.get_attribute("id") or "").split("-")[-1]
        header = li.query_selector("h3")
        if header:
            name_el = header.query_selector('[class*="username"]')
            if name_el:
                current_author = name_el.inner_text().strip()
        time_el = li.query_selector('[id^="message-timestamp"]')
        created_at = time_el.get_attribute("datetime") if time_el else ""
        posts.append(
            {
                "id": msg_id,
                "author": current_author,
                "text": msg_el.inner_text().strip(),
                "created_at": created_at,
                "url": "",
            }
        )
    return posts


def _fetch(known_ids, headless, max_total=60):
    new_posts = []
    seen_this_run = set()
    urls = _channel_urls()
    if not urls:
        print("No Discord channels configured - add some in the web UI or set DISCORD_CHANNEL_URLS.")
        return []
    with browser_page(headless=headless) as page:
        page.goto(urls[0], wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
        if "/login" in page.url or "/oauth2" in page.url:
            if headless:
                raise LoginRequired(_require_login_message())
            print("Log in to Discord in the opened browser window...")
            page.wait_for_url("**/channels/**", timeout=0)
            page.wait_for_timeout(3000)
        for url in urls:
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                try:
                    page.wait_for_selector('[id^="message-content"]', timeout=20000)
                except Exception:
                    pass
                page.wait_for_timeout(2000)
                collected = []
                for _ in range(SCROLLS_PER_CHANNEL):
                    for post in _extract_messages(page):
                        if post["id"] and post["id"] not in seen_this_run:
                            seen_this_run.add(post["id"])
                            collected.append(post)
                    if any(p["id"] in known_ids for p in collected):
                        break
                    page.keyboard.press("PageUp")
                    page.wait_for_timeout(1500)
                fresh = [p for p in collected if p["id"] not in known_ids]
                new_posts.extend(fresh[:MAX_PER_CHANNEL])
            except Exception as e:
                print(f"Warning: {url} failed: {e}", file=sys.stderr)
                continue
    return new_posts[:max_total]


def fetch_new_posts(known_ids, max_total=60):
    return fetch_with_relogin(_fetch, known_ids)
