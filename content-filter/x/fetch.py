import time

from core.browser import LoginRequired, browser_page, fetch_with_relogin

HOME_URL = "https://x.com/home"


def _extract_articles(page):
    posts = []
    for art in page.query_selector_all('article[data-testid="cellInnerDiv"]'):
        tweet = art.query_selector('[data-testid="tweet"]')
        if tweet is None:
            continue
        link = tweet.query_selector('a[href*="/status/"]')
        time_el = tweet.query_selector("time")
        if link is None or time_el is None:
            continue
        href = link.get_attribute("href") or ""
        parts = href.strip("/").split("/")
        if len(parts) < 3 or parts[-2] != "status":
            continue
        text_el = tweet.query_selector('[data-testid="tweetText"]')
        posts.append(
            {
                "id": parts[-1],
                "author": f"@{parts[0]}",
                "text": text_el.inner_text() if text_el else "",
                "created_at": time_el.get_attribute("datetime"),
                "url": f"https://x.com/{parts[0]}/status/{parts[-1]}",
            }
        )
    return posts


def _require_login_message():
    return (
        "Not logged in to X in the shared browser profile. Run this once headed "
        "(no CF_HEADLESS) and log in manually; the profile is reused afterwards."
    )


def _fetch(known_ids, headless, max_posts=50, max_scrolls=10, stop_after_known=20):
    new_posts = []
    seen_this_run = set()
    consecutive_known = 0
    with browser_page(headless=headless) as page:
        page.goto(HOME_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
        url = page.url.rstrip("/")
        logged_out = url == "https://x.com" or "/login" in url or "/i/flow" in url
        logged_out = logged_out or (
            page.query_selector('[data-testid="SideNav_AccountSwitcher_Button"]')
            is None
        )
        if logged_out:
            if headless:
                raise LoginRequired(_require_login_message())
            print("Log in to X in the opened browser window...")
            page.goto("https://x.com/i/flow/login", wait_until="domcontentloaded")
            page.wait_for_url("**/home", timeout=0)
            page.wait_for_timeout(3000)
        try:
            page.wait_for_selector('article[data-testid="cellInnerDiv"]', timeout=60000)
        except Exception:
            if headless:
                raise LoginRequired(_require_login_message())
            print("Waiting for the home timeline (finish any onboarding screens)...")
            deadline = time.time() + 300
            while time.time() < deadline:
                if page.query_selector('article[data-testid="cellInnerDiv"]'):
                    break
                page.wait_for_timeout(2000)
            else:
                raise RuntimeError(
                    f"Timeline did not appear within 5 minutes (last URL: {page.url})"
                )
        scrolls = 0
        while len(new_posts) < max_posts and scrolls < max_scrolls:
            for post in _extract_articles(page):
                if post["id"] in seen_this_run:
                    continue
                seen_this_run.add(post["id"])
                if post["id"] in known_ids:
                    consecutive_known += 1
                    continue
                consecutive_known = 0
                new_posts.append(post)
            if consecutive_known >= stop_after_known:
                break
            page.mouse.wheel(0, 3000)
            page.wait_for_timeout(1500)
            scrolls += 1
    return new_posts[:max_posts]


def fetch_new_posts(known_ids):
    return fetch_with_relogin(_fetch, known_ids)
