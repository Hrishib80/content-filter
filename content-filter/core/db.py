import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    id TEXT,
    platform TEXT,
    author TEXT,
    text TEXT,
    url TEXT DEFAULT '',
    created_at TEXT,
    score INTEGER,
    category TEXT,
    reason TEXT,
    notified INTEGER DEFAULT 0,
    seen_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (platform, id)
);
CREATE TABLE IF NOT EXISTS sources (
    platform TEXT,
    value TEXT,
    PRIMARY KEY (platform, value)
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
    platform TEXT,
    id TEXT,
    rating INTEGER,
    ts TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (platform, id)
);
"""


def init_db(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def known_ids(conn, platform):
    return {
        row[0]
        for row in conn.execute(
            "SELECT id FROM posts WHERE platform = ?", (platform,)
        )
    }


def save_post(conn, platform, post):
    conn.execute(
        "INSERT OR IGNORE INTO posts (id, platform, author, text, url, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            post["id"],
            platform,
            post["author"],
            post["text"],
            post.get("url", ""),
            post.get("created_at"),
        ),
    )
    conn.commit()


def update_classification(conn, platform, post_id, score, category, reason, notified):
    conn.execute(
        "UPDATE posts SET score = ?, category = ?, reason = ?, notified = ? "
        "WHERE platform = ? AND id = ?",
        (score, category, reason, int(notified), platform, post_id),
    )
    conn.commit()
