import json

from core import config, db

DEFAULT_SETTINGS = {
    "interests": config.INTERESTS,
    "not_interested": config.NOT_INTERESTED,
    "score_threshold": config.SCORE_THRESHOLD,
}


def _conn():
    return db.init_db(config.DB_PATH)


def get_sources(platform):
    with _conn() as conn:
        rows = conn.execute(
            "SELECT value FROM sources WHERE platform = ? ORDER BY rowid",
            (platform,),
        ).fetchall()
    return [r[0] for r in rows]


def add_source(platform, value):
    with _conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO sources VALUES (?, ?)",
            (platform, value.strip()),
        )
        conn.commit()


def remove_source(platform, value):
    with _conn() as conn:
        conn.execute(
            "DELETE FROM sources WHERE platform = ? AND value = ?",
            (platform, value.strip()),
        )
        conn.commit()


def seed_sources(defaults):
    with _conn() as conn:
        for platform, values in defaults.items():
            count = conn.execute(
                "SELECT COUNT(*) FROM sources WHERE platform = ?", (platform,)
            ).fetchone()[0]
            if count == 0 and values:
                conn.executemany(
                    "INSERT OR IGNORE INTO sources VALUES (?, ?)",
                    [(platform, v) for v in values],
                )
        conn.commit()


def get_setting(key):
    with _conn() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
    if row:
        return json.loads(row[0])
    return DEFAULT_SETTINGS[key]


def set_setting(key, value):
    with _conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings VALUES (?, ?)",
            (key, json.dumps(value)),
        )
        conn.commit()


def get_interests():
    return get_setting("interests")


def get_not_interested():
    return get_setting("not_interested")


def get_threshold():
    return int(get_setting("score_threshold"))


def save_feedback(platform, post_id, rating):
    with _conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO feedback VALUES (?, ?, ?, datetime('now'))",
            (platform, post_id, rating),
        )
        conn.commit()


def get_feedback_rating(platform, post_id):
    with _conn() as conn:
        row = conn.execute(
            "SELECT rating FROM feedback WHERE platform = ? AND id = ?",
            (platform, post_id),
        ).fetchone()
    return row[0] if row else None


def get_feedback_examples(limit=6):
    with _conn() as conn:
        rows = conn.execute(
            "SELECT f.rating, p.text FROM feedback f "
            "JOIN posts p ON p.platform = f.platform AND p.id = f.id "
            "ORDER BY f.ts DESC LIMIT ?",
            (limit,),
        ).fetchall()
    liked = [r[1][:200] for r in rows if r[0] > 0]
    disliked = [r[1][:200] for r in rows if r[0] < 0]
    return liked, disliked
