import re
import sqlite3
import xml.etree.ElementTree as ET

import requests

from core import config

DEFAULT_CHANNELS = ["@YannicKilcher", "@AIExplained-Official", "@1littlecoder", "@sebastianraschka"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
}

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}


def _channel_id_for_handle(handle):
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS yt_channels "
        "(handle TEXT PRIMARY KEY, channel_id TEXT)"
    )
    row = conn.execute(
        "SELECT channel_id FROM yt_channels WHERE handle = ?", (handle,)
    ).fetchone()
    if row:
        conn.close()
        return row[0]
    resp = requests.get(f"https://www.youtube.com/{handle}", headers=HEADERS, timeout=30)
    match = re.search(r'"externalId":"(UC[\w-]+)"', resp.text)
    if not match:
        conn.close()
        raise RuntimeError(f"Could not resolve channel id for {handle}")
    channel_id = match.group(1)
    conn.execute(
        "INSERT OR REPLACE INTO yt_channels VALUES (?, ?)", (handle, channel_id)
    )
    conn.commit()
    conn.close()
    return channel_id


def _fetch_channel(channel_id, known_ids):
    resp = requests.get(
        f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}",
        headers=HEADERS,
        timeout=30,
    )
    if resp.status_code == 404:
        raise RuntimeError(f"RSS feed not found for {channel_id}")
    resp.raise_for_status()
    root = ET.fromstring(resp.text)
    posts = []
    for entry in root.findall("atom:entry", NS):
        vid = entry.find("yt:videoId", NS)
        title_el = entry.find("atom:title", NS)
        published = entry.find("atom:published", NS)
        author_el = entry.find("atom:author/atom:name", NS)
        media_group = entry.find("media:group", NS)
        description = ""
        if media_group is not None:
            desc_el = media_group.find("media:description", NS)
            if desc_el is not None and desc_el.text:
                description = desc_el.text
        if vid is None or vid.text in known_ids:
            continue
        title = title_el.text if title_el is not None else ""
        text = title + ("\n\n" + description[:1200] if description else "")
        posts.append(
            {
                "id": vid.text,
                "author": author_el.text if author_el is not None else "",
                "text": text,
                "created_at": published.text if published is not None else "",
                "url": f"https://www.youtube.com/watch?v={vid.text}",
            }
        )
    return posts


def _channels():
    from core import store

    return store.get_sources("youtube") or DEFAULT_CHANNELS


def fetch_new_posts(known_ids, max_total=30):
    new_posts = []
    for handle in _channels():
        try:
            channel_id = _channel_id_for_handle(handle)
            posts = _fetch_channel(channel_id, known_ids)
        except Exception as e:
            print(f"Warning: {handle} failed: {e}")
            continue
        new_posts.extend(posts)
    return new_posts[:max_total]
