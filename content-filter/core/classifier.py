import json
import re

import requests

from core import config, store

SYSTEM_PROMPT = (
    "You classify social media posts for a specific user. Be strict and skeptical: "
    "the vast majority of posts are NOT interesting and must score below 7. "
    "Score 9-10 ONLY for major announcements, working tools/code, benchmarks with "
    "numbers, or papers with immediate practical value. Routine questions, "
    "discussions, career/academia admin, opinions, and project showcases without "
    "evidence score 6 or less. "
    "Respond ONLY with a single JSON object and nothing else: "
    '{"interesting": bool, "score": <int 1-10>, "category": "<short label>", '
    '"reason": "<one sentence why it matters or not>"}'
)


def passes_prefilter(text):
    text = text.lower().strip()
    if len(text) < config.MIN_TEXT_LEN:
        return False
    return not any(kw in text for kw in config.BLOCK_KEYWORDS)


def _feedback_block():
    liked, disliked = store.get_feedback_examples()
    if not liked and not disliked:
        return ""
    parts = []
    if liked:
        parts.append(
            "Posts the user recently marked as interesting:\n- "
            + "\n- ".join(liked)
        )
    if disliked:
        parts.append(
            "Posts the user recently marked as NOT interesting:\n- "
            + "\n- ".join(disliked)
        )
    return (
        "\n\nUser feedback history - score content similar to their liked posts "
        "higher and similar to disliked posts lower:\n" + "\n".join(parts) + "\n"
    )


def classify(platform, author, text):
    user_prompt = (
        f"The post comes from {platform}.\n"
        f"The user is interested in: {', '.join(store.get_interests())}.\n"
        f"The user is NOT interested in: {', '.join(store.get_not_interested())}.\n"
        f"{_feedback_block()}\n"
        f"Post by {author}:\n{text}"
    )
    resp = requests.post(
        config.API_URL,
        headers={
            "Authorization": f"Bearer {config.API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": config.MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        },
        timeout=90,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON in LLM response: {content!r}")
    data = json.loads(match.group(0))
    return {
        "interesting": bool(data.get("interesting", False)),
        "score": int(data.get("score", 0)),
        "category": str(data.get("category", "")),
        "reason": str(data.get("reason", "")),
    }
