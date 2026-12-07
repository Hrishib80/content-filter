import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import classifier, config, db, notify, store
from reddit import fetch


def main():
    conn = db.init_db(config.DB_PATH)
    known = db.known_ids(conn, "reddit")
    print(f"Known reddit posts in DB: {len(known)}")

    try:
        posts = fetch.fetch_new_posts(known)
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"New posts fetched: {len(posts)}")

    alerts = classified = 0
    for post in posts:
        db.save_post(conn, "reddit", post)
        if not classifier.passes_prefilter(post["text"]):
            continue
        label = f"{post['author']} in r/{post['subreddit']}"
        try:
            result = classifier.classify("Reddit", label, post["text"])
        except Exception as e:
            print(f"Classification failed for {post['id']}: {e}", file=sys.stderr)
            continue
        classified += 1
        is_alert = result["interesting"] and result["score"] >= store.get_threshold()
        db.update_classification(
            conn, "reddit", post["id"], result["score"], result["category"],
            result["reason"], notified=is_alert,
        )
        if is_alert:
            notify.notify("Reddit", post, result)
            alerts += 1

    print(f"Classified: {classified}, alerts: {alerts}")


if __name__ == "__main__":
    main()
