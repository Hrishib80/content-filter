# content-filter

A personal AI feed filter: watches multiple platforms, classifies every new post
against your interest profile with an LLM, and alerts you only when something is
genuinely worth your attention.

```
  X / Reddit / YouTube / Telegram / HN / Discord
                    │
        platform fetcher (per platform/)
                    │
                    ▼
          dedup (SQLite, data/posts.db)
                    │
                    ▼
         cheap prefilter (keywords/length)
                    │
                    ▼
       LLM classifier (strict scoring 1-10)
                    │
        score >= threshold? ── no ──▶ store only
                    │ yes
                    ▼
            console alert + why it matters
```

## Why not just use a page-monitor bot?

Tools like Distill, Follow That Page, or RSS-bot watchers can only track
**public URLs**. This project instead drives a real, logged-in browser profile,
so it reads content behind your own accounts — things no public-URL monitor can
see:

- **X** — your personalized home feed (not a public timeline)
- **Discord** — private channels where you're a member; no admin rights or bot
  invite needed
- **LinkedIn** — your feed
- **Reddit** — rides through the anti-bot wall with real browser cookies

Public platforms (Hacker News, YouTube, Telegram) need no login at all.

## Platforms

| Platform | Method | Status |
|----------|--------|--------|
| Reddit | Browser-context JSON API (`r/<sub>/new.json`) | working |
| YouTube | Channel RSS feeds (handle auto-resolved) | working |
| Telegram | Public channel web preview (`t.me/s/<name>`) | working |
| Hacker News | Official Firebase API v0 | working |
| Discord | Logged-in web scraping (shared profile) | working |
| X | Logged-in web scraping (shared profile) | needs first-run login |
| LinkedIn | Logged-in web scraping (shared profile) | experimental |

## Setup

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
./.venv/bin/playwright install chromium
cp .env.example .env        # then set FREELLM_API_KEY
```

## Usage

One-shot per run — each script fetches what's new, classifies it, prints alerts,
and exits. Schedule with cron to poll.

```bash
./.venv/bin/python reddit/watch.py
./.venv/bin/python youtube/watch.py
./.venv/bin/python telegram/watch.py
./.venv/bin/python hn/watch.py
CF_HEADLESS=1 ./.venv/bin/python discord/watch.py   # browser-based
CF_HEADLESS=1 ./.venv/bin/python x/watch.py         # browser-based
```

### First-run logins (browser-based platforms)

X, Discord, and LinkedIn require a one-time **headed** run: launch the watcher
without `CF_HEADLESS`, log in inside the window that opens, and the session is
stored in the shared `browser_profile/` for all future headless runs.

Reddit's bot-wall occasionally requires a headed run too; cookies are reused
afterwards.

## Web UI

```bash
./.venv/bin/python -m webapp.app        # then open http://127.0.0.1:5055
```

- **Feed** — recent classified posts with 👍/👎 buttons; your ratings are fed
  back into future classifications automatically
- **Sources & Logins** — add/remove what each platform tracks (subreddits,
  YouTube handles, Telegram channels, Discord channel URLs), see login status
  for browser-based platforms, open a headed login window, or trigger a run
- **Interest Profile** — edit interests / not-interested lists and the alert
  threshold

Sources configured in the UI are stored in SQLite; CLI watchers pick them up
automatically.

## Configuration

- `core/config.py` — LLM endpoint/model, alert threshold, interest profile,
  prefilter keywords
- `<platform>/fetch.py` — per-platform source lists (subreddits, channels,
  feed URLs)

## Data & dedup

All seen posts live in `data/posts.db` (SQLite), keyed by `(platform, id)`,
with classification results and alert history. Delete the file to start fresh.

## Notes

- Automated access may violate platform terms of service; keep polling volumes
  low and use accounts you're willing to disconnect.
- The classifier prompt is intentionally strict: most posts must score below 7.
  Tune `SCORE_THRESHOLD` in `core/config.py` if alerts are too noisy or sparse.
