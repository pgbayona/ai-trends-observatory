import httpx
import time
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from classifier.scorer import score_text
from db.queries import insert_article
from .ai_filter import is_ai_related

FIREBASE = "https://hacker-news.firebaseio.com/v0"
BEST_URL  = f"{FIREBASE}/beststories.json"
ITEM_URL  = f"{FIREBASE}/item/{{id}}.json"


def _fetch_item(item_id):
    try:
        r = httpx.get(ITEM_URL.format(id=item_id), timeout=8)
        return r.json()
    except Exception:
        return None


def fetch_hackernews(keywords, max_items=200, lookback_days=30):
    cutoff_ts = int(time.time()) - (lookback_days * 24 * 60 * 60)
    print(f"[HN] Fetching best stories from last {lookback_days} days ...")

    # Get the best story IDs (already sorted by HN's own Best algorithm)
    try:
        resp = httpx.get(BEST_URL, timeout=15)
        best_ids = resp.json()
    except Exception as e:
        print(f"[HN] Error fetching best story list: {e}")
        return 0

    # Fetch story details in parallel — take top 400 IDs (most will be recent enough)
    candidates = []
    with ThreadPoolExecutor(max_workers=20) as pool:
        futures = {pool.submit(_fetch_item, sid): sid for sid in best_ids[:400]}
        for future in as_completed(futures):
            item = future.result()
            if not item:
                continue
            if item.get("type") != "story":
                continue
            if (item.get("time") or 0) < cutoff_ts:
                continue
            candidates.append(item)

    # Sort by score descending (highest-voted first)
    candidates.sort(key=lambda x: x.get("score", 0), reverse=True)

    count = 0
    for item in candidates:
        if count >= max_items:
            break

        title = (item.get("title") or "").strip()
        url   = item.get("url") or f"https://news.ycombinator.com/item?id={item['id']}"
        text  = item.get("text") or ""

        if not title:
            continue
        if not is_ai_related(title, text):
            continue

        published_at = datetime.fromtimestamp(item["time"], tz=timezone.utc)
        audiences, scores = score_text(title, text, source="Hacker News")
        metadata = {
            "hn_score":    item.get("score") or 0,
            "hn_comments": item.get("descendants") or 0,
        }
        insert_article(title, url, text, "Hacker News", "hackernews",
                       published_at, audiences, scores, metadata)
        count += 1

    print(f"[HN] {count} best stories ingested")
    return count
