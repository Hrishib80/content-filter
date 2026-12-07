def notify(platform, post, result):
    print("=" * 60)
    print(
        f"[ALERT][{platform}] {post['author']}  "
        f"score {result['score']}/10  [{result['category']}]"
    )
    print(post["text"][:280])
    print(f"Why: {result['reason']}")
    print(post.get("url", ""))
    print("=" * 60)
