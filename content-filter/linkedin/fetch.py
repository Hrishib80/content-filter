import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import config
from core.browser import LoginRequired, browser_page, fetch_with_relogin

FEED_URL = "https://www.linkedin.com/feed/"

MAX_POSTS = 40
MAX_SCROLLS = 6


def _require_login_message():
    return (
        "Not logged in to LinkedIn in the shared browser profile. Run once headed "
        "(no CF_HEADLESS) and log in manually; the profile is reused afterwards."
    )


def _extract_posts(page):
    posts = []
    seen = set()
    for card in page.query_selector_all("div.feed-shared-update-v2"):
        urn = card.get_attribute("data-urn") or ""
        match = re.search(r"urn:li:(?:activity|share):(\d+)", urn)
        if not match:
            continue
        pid = match.group(1)
        if pid in seen:
            continue
        seen.add(pid)
        commentary = card.query_selector(".feed-shared-update-v2__commentary")
        text_el = (
            commentary.query_selector(".break-words")
            if commentary
            else card.query_selector(".break-words")
        )
        text = text_el.inner_text().strip() if text_el else ""
        author = ""
        name_el = card.query_selector(
            ".update-components-actor__title span[aria-hidden='true']"
        )
        if name_el is None:
            name_el = card.query_selector("[data-test-actor-name]")
        if name_el:
            author = name_el.inner_text().strip()
        link_el = card.query_selector("a[href*='/feed/update/urn:li:activity:']")
        url = f"https://www.linkedin.com/feed/update/urn:li:activity:{pid}"
        if link_el:
            url = link_el.get_attribute("href").split("?")[0]
        posts.append(
            {
                "id": pid,
                "author": author,
                "text": text,
                "created_at": "",
                "url": url,
            }
        )
    return [p for p in posts if p["text"]]


def _fetch(known_ids, headless):
    new_posts = []
    seen_this_run = set()
    consecutive_known = 0
    with browser_page(headless=headless) as page:
        page.goto(FEED_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
        url = page.url
        if "/login" in url or "authwall" in url or "linkedin.com/checkpoint" in url:
            if headless:
                raise LoginRequired(_require_login_message())
            print("Log in to LinkedIn in the opened browser window...")
            page.wait_for_url("**/feed/**", timeout=0)
            page.wait_for_timeout(3000)
        try:
            page.wait_for_selector("div.feed-shared-update-v2", timeout=20000)
        except Exception:
            raise RuntimeError(
                f"Feed not found (are you logged in?) last URL: {page.url}"
            )
        scrolls = 0
        while len(new_posts) < MAX_POSTS and scrolls < MAX_SCROLLS:
            for post in _extract_posts(page):
                if post["id"] in seen_this_run:
                    continue
                seen_this_run.add(post["id"])
                if post["id"] in known_ids:
                    consecutive_known += 1
                    continue
                consecutive_known = 0
                new_posts.append(post)
            if consecutive_known >= 20:
                break
            page.mouse.wheel(0, 3000)
            page.wait_for_timeout(2000)
            scrolls += 1
    return new_posts[:MAX_POSTS]


def fetch_new_posts(known_ids):
    return fetch_with_relogin(_fetch, known_ids)
