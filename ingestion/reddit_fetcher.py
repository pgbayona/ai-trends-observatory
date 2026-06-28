import os
import praw
from datetime import datetime
from classifier.scorer import score_text
from db.queries import insert_article

def _get_reddit():
    client_id = os.getenv("REDDIT_CLIENT_ID")
    client_secret = os.getenv("REDDIT_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise EnvironmentError(
            "Reddit credentials not set. Add REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET to your .env file.\n"
            "Get credentials at: https://www.reddit.com/prefs/apps (create a 'script' app)"
        )
    return praw.Reddit(
        client_id=client_id,
        client_secret=client_secret,
        user_agent="AITrendsObservatory/1.0",
    )


def fetch_subreddit(reddit, subreddit, max_posts=20):
    count = 0
    try:
        sub = reddit.subreddit(subreddit)
        for post in sub.new(limit=max_posts):
            title = post.title.strip()
            url = post.url.strip()
            selftext = post.selftext.strip() if post.selftext else ""
            published_at = datetime.utcfromtimestamp(post.created_utc)

            if not title or not url:
                continue

            audiences, scores = score_text(title, selftext)
            insert_article(title, url, selftext, f"r/{subreddit}", "reddit", published_at, audiences, scores)
            count += 1
    except Exception as e:
        print(f"[Reddit] Error fetching r/{subreddit}: {e}")

    print(f"[Reddit] r/{subreddit}: {count} posts")
    return count


def fetch_all_subreddits(subreddits, max_posts=20):
    try:
        reddit = _get_reddit()
    except EnvironmentError as e:
        print(f"[Reddit] Skipping — {e}")
        return 0

    total = 0
    for sub in subreddits:
        total += fetch_subreddit(reddit, sub, max_posts)
    return total
