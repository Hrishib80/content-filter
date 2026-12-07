import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flask import Flask, flash, redirect, render_template, request, url_for

from core import db, store

ROOT = Path(__file__).resolve().parent.parent

RUN_SCRIPTS = {
    "reddit": "reddit/watch.py",
    "youtube": "youtube/watch.py",
    "telegram": "telegram/watch.py",
    "hackernews": "hn/watch.py",
    "discord": "discord/watch.py",
    "x": "x/watch.py",
    "linkedin": "linkedin/watch.py",
}

SOURCE_PLATFORMS = {
    "reddit": ("Subreddits (no r/ prefix)", "LocalLLaMA"),
    "youtube": ("YouTube @handles", "@handle"),
    "telegram": ("Telegram public channels (no @)", "channel_name"),
    "discord": ("Discord channel URLs", "https://discord.com/channels/<server>/<channel>"),
}

LOGIN_PLATFORMS = ["x", "discord", "linkedin"]

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "dev-content-filter")


def _seed():
    from reddit.fetch import DEFAULT_SUBREDDITS
    from telegram.fetch import DEFAULT_CHANNELS
    from youtube.fetch import DEFAULT_CHANNELS as YT_CHANNELS

    store.seed_sources(
        {
            "reddit": DEFAULT_SUBREDDITS,
            "youtube": YT_CHANNELS,
            "telegram": DEFAULT_CHANNELS,
        }
    )


def _probe(platform):
    from core.browser import browser_page

    try:
        with browser_page(headless=True) as page:
            if platform == "x":
                page.goto("https://x.com/home", wait_until="domcontentloaded")
                page.wait_for_timeout(4000)
                ok = "/login" not in page.url and (
                    page.query_selector(
                        '[data-testid="SideNav_AccountSwitcher_Button"]'
                    )
                    is not None
                )
            elif platform == "discord":
                page.goto(
                    "https://discord.com/channels/@me", wait_until="domcontentloaded"
                )
                page.wait_for_timeout(4000)
                ok = "/login" not in page.url
            elif platform == "linkedin":
                page.goto(
                    "https://www.linkedin.com/feed/", wait_until="domcontentloaded"
                )
                page.wait_for_timeout(5000)
                u = page.url
                ok = "/login" not in u and "authwall" not in u
            else:
                return None, ""
        return ok, ""
    except Exception as e:
        return False, str(e)[:120]


def _recent_posts(limit=60):
    conn = db.init_db(str(ROOT / "data" / "posts.db"))
    rows = conn.execute(
        "SELECT platform, id, author, text, url, score, category, reason, seen_at "
        "FROM posts ORDER BY seen_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    out = []
    for r in rows:
        post = dict(
            zip(
                [
                    "platform", "id", "author", "text", "url",
                    "score", "category", "reason", "seen_at",
                ],
                r,
            )
        )
        post["rating"] = store.get_feedback_rating(post["platform"], post["id"])
        out.append(post)
    return out


@app.route("/")
def index():
    return render_template("index.html", posts=_recent_posts())


@app.post("/feedback")
def feedback():
    store.save_feedback(
        request.form["platform"], request.form["id"], int(request.form["rating"])
    )
    flash("Feedback saved - it will shape future classifications.")
    return redirect(url_for("index"))


@app.route("/sources")
def sources():
    _seed()
    data = {}
    for platform, (label, placeholder) in SOURCE_PLATFORMS.items():
        values = store.get_sources(platform)
        data[platform] = {"label": label, "placeholder": placeholder, "entries": values}
    statuses = {}
    for platform in LOGIN_PLATFORMS:
        ok, err = _probe(platform)
        statuses[platform] = {"ok": ok, "err": err}
    return render_template(
        "sources.html", sources=data, statuses=statuses, runnable=RUN_SCRIPTS
    )


@app.post("/sources/add")
def add_source():
    store.add_source(request.form["platform"], request.form["value"])
    flash("Source added.")
    return redirect(url_for("sources"))


@app.post("/sources/remove")
def remove_source():
    store.remove_source(request.form["platform"], request.form["value"])
    flash("Source removed.")
    return redirect(url_for("sources"))


@app.route("/settings")
def settings():
    return render_template(
        "settings.html",
        interests=store.get_interests(),
        not_interested=store.get_not_interested(),
        threshold=store.get_threshold(),
    )


@app.post("/settings")
def save_settings():
    interests = [
        line.strip() for line in request.form["interests"].splitlines() if line.strip()
    ]
    not_interested = [
        line.strip()
        for line in request.form["not_interested"].splitlines()
        if line.strip()
    ]
    try:
        threshold = max(1, min(10, int(request.form["threshold"])))
    except ValueError:
        threshold = 9
    store.set_setting("interests", interests)
    store.set_setting("not_interested", not_interested)
    store.set_setting("score_threshold", threshold)
    flash("Settings saved.")
    return redirect(url_for("settings"))


@app.post("/run/<platform>")
def run(platform):
    script = RUN_SCRIPTS.get(platform)
    if not script:
        flash(f"Unknown platform {platform}.")
        return redirect(url_for("sources"))
    env = dict(os.environ, CF_HEADLESS="1")
    try:
        proc = subprocess.run(
            [sys.executable, str(ROOT / script)],
            capture_output=True,
            text=True,
            timeout=1200,
            cwd=str(ROOT),
            env=env,
        )
        tail = "\n".join((proc.stdout + proc.stderr).splitlines()[-8:])
        flash(f"{platform} finished:\n{tail or '(no output)'}")
    except subprocess.TimeoutExpired:
        flash(f"{platform} timed out.")
    return redirect(url_for("index"))


@app.post("/login/<platform>")
def login(platform):
    script = RUN_SCRIPTS.get(platform)
    if not script or platform not in LOGIN_PLATFORMS:
        flash(f"No login needed for {platform}.")
        return redirect(url_for("sources"))
    env = dict(os.environ)
    env.pop("CF_HEADLESS", None)
    log = open(ROOT / f"data/login_{platform}.log", "w")
    subprocess.Popen(
        [sys.executable, str(ROOT / script)],
        stdout=log,
        stderr=subprocess.STDOUT,
        cwd=str(ROOT),
        env=env,
    )
    flash(
        f"A browser window is opening for {platform} - log in there. "
        f"This page can be closed; check status in a minute."
    )
    return redirect(url_for("sources"))


if __name__ == "__main__":
    db.init_db(str(ROOT / "data" / "posts.db"))
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5055)))
