from contextlib import contextmanager

from playwright.sync_api import sync_playwright

from core import config


class LoginRequired(RuntimeError):
    pass


@contextmanager
def browser_page(headless=None):
    if headless is None:
        headless = config.HEADLESS
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(config.PROFILE_DIR), headless=headless
        )
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            yield page
        finally:
            ctx.close()


def fetch_with_relogin(fetch_fn, known_ids):
    from core import config

    try:
        return fetch_fn(known_ids, config.HEADLESS)
    except LoginRequired:
        print("Credentials missing/expired - opening browser for manual login...")
        result = fetch_fn(known_ids, False)
        print("Login captured; future runs stay headless.")
        return result
