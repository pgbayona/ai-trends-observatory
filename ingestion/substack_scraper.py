import httpx
from datetime import datetime, timezone
from dateutil import parser as dateparser
from classifier.scorer import score_text
from db.queries import insert_article
from .ai_filter import is_ai_related

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AITrendsObservatory/1.0)"}

SUBSTACK_SOURCES = [
    {"name": "Import AI",    "slug": "importai"},
    {"name": "AI Snake Oil", "slug": "aisnakeoil"},
    {"name": "The Gradient", "slug": "thegradientpub"},
]


def _fetch_substack_archive(name, slug, lookback_days=30):
    url = f"https://{slug}.substack.com/api/v1/posts?limit=50&offset=0"
    try:
        resp = httpx.get(url, headers=HEADERS, timeout=15, follow_redirects=True)
        posts = resp.json()
    except Exception as e:
        print(f"[Substack] Error fetching {name}: {e}")
        return 0

    if not isinstance(posts, list):
        posts = posts.get("posts", [])

    from datetime import timedelta
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    count = 0

    for post in posts:
        title = (post.get("title") or "").strip()
        slug_post = post.get("slug", "")
        link = f"https://{slug}.substack.com/p/{slug_post}"
        subtitle = (post.get("subtitle") or "").strip()
        body = (post.get("body_text") or subtitle).strip()

        published_raw = post.get("post_date") or post.get("published_at")
        published_at = None
        if published_raw:
            try:
                published_at = dateparser.parse(published_raw)
                if published_at and published_at.tzinfo is None:
                    published_at = published_at.replace(tzinfo=timezone.utc)
            except Exception:
                pass

        if published_at and published_at < cutoff:
            continue
        if not title or not link:
            continue
        if not is_ai_related(title, body):
            continue

        audiences, scores = score_text(title, body, source=name)
        insert_article(title, link, body, name, "newsletter", published_at or datetime.now(timezone.utc), audiences, scores)
        count += 1

    return count


def fetch_all_substack(lookback_days=30):
    total = 0
    for src in SUBSTACK_SOURCES:
        try:
            count = _fetch_substack_archive(src["name"], src["slug"], lookback_days)
            print(f"[Substack] {src['name']}: {count} items")
            total += count
        except Exception as e:
            print(f"[Substack] Error on {src['name']}: {e}")
    return total
