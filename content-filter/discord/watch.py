import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import classifier, config, db, notify, store
from discord import fetch


def main():
    conn = db.init_db(config.DB_PATH)
    known = db.known_ids(conn, "discord")
    print(f"Known discord messages in DB: {len(known)}")

    try:
        posts = fetch.fetch_new_posts(known)
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"New messages fetched: {len(posts)}")

    alerts = classified = 0
    for post in posts:
        db.save_post(conn, "discord", post)
        if not classifier.passes_prefilter(post["text"]):
            continue
        try:
            result = classifier.classify("Discord", post["author"], post["text"])
        except Exception as e:
            print(f"Classification failed for {post['id']}: {e}", file=sys.stderr)
            continue
        classified += 1
        is_alert = result["interesting"] and result["score"] >= store.get_threshold()
        db.update_classification(
            conn, "discord", post["id"], result["score"], result["category"],
            result["reason"], notified=is_alert,
        )
        if is_alert:
            notify.notify("Discord", post, result)
            alerts += 1

    print(f"Classified: {classified}, alerts: {alerts}")


if __name__ == "__main__":
    main()
