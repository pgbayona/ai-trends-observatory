import feedparser
from datetime import datetime, timedelta, timezone
from dateutil import parser as dateparser
from classifier.scorer import score_text
from db.queries import insert_article
from .ai_filter import is_ai_related


def fetch_rss(source_cfg, lookback_days=30):
    name = source_cfg["name"]
    url = source_cfg["url"]
    source_type = source_cfg.get("type", "rss")
    apply_filter = source_cfg.get("ai_filter", True)
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

    print(f"[RSS] Fetching {name} ...")
    feed = feedparser.parse(url)
    count = 0
    skipped = 0

    for entry in feed.entries:
        title = entry.get("title", "").strip()
        link = entry.get("link", "").strip()
        summary = entry.get("summary", entry.get("description", "")).strip()

        if not title or not link:
            continue

        # Parse date first so we can apply lookback filter
        published_at = None
        for field in ("published", "updated", "created"):
            raw = entry.get(field)
            if raw:
                try:
                    published_at = dateparser.parse(raw)
                    if published_at and published_at.tzinfo is None:
                        published_at = published_at.replace(tzinfo=timezone.utc)
                except Exception:
                    pass
                break

        if published_at is None:
            published_at = datetime.now(timezone.utc)

        # Skip articles older than lookback window
        if published_at < cutoff:
            skipped += 1
            continue

        if apply_filter and not is_ai_related(title, summary):
            skipped += 1
            continue

        audiences, scores = score_text(title, summary, source=name)
        insert_article(title, link, summary, name, source_type, published_at, audiences, scores)
        count += 1

    label = f"{count} items" + (f" ({skipped} filtered)" if skipped else "")
    print(f"[RSS] {name}: {label}")
    return count


def fetch_all_rss(rss_configs, lookback_days=30):
    total = 0
    for cfg in rss_configs:
        try:
            total += fetch_rss(cfg, lookback_days=lookback_days)
        except Exception as e:
            print(f"[RSS] Error fetching {cfg['name']}: {e}")
    return total
