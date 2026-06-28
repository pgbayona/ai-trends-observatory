import math
from datetime import datetime, timezone
from .audience_profile import get_profiler

SOURCE_AUTHORITY = {
    "newsletter": 1.4,
    "international": 1.2,
    "analysis": 1.3,
    "hackernews": 1.0,
}

# Scoring weights — must sum to 1.0
W_SEMANTIC = 0.60
W_RECENCY = 0.30
W_ENGAGEMENT = 0.10


def _recency_weight(published_at_str, half_life_days=7):
    if not published_at_str:
        return 0.1
    try:
        dt = datetime.fromisoformat(published_at_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        days_old = max(0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400)
        return math.exp(-0.693 * days_old / half_life_days)
    except Exception:
        return 0.1


def _engagement_score(article):
    meta = article.get("metadata") or {}
    hn_score = meta.get("hn_score", 0) or 0
    hn_comments = meta.get("hn_comments", 0) or 0
    if hn_score == 0 and hn_comments == 0:
        return 0.5  # neutral for non-HN articles
    raw = math.log1p(hn_score) + 0.5 * math.log1p(hn_comments)
    return min(1.0, raw / 6.2)


def _pick_score(article, audience, profiler):
    semantic = profiler.semantic_similarity(article, audience)
    recency = _recency_weight(article.get("published_at"))
    engagement = _engagement_score(article)
    authority = SOURCE_AUTHORITY.get(article.get("source_type", ""), 1.0)

    composite = (
        W_SEMANTIC * semantic
        + W_RECENCY * recency
        + W_ENGAGEMENT * engagement
    )
    return composite * authority, {
        "semantic_sim": round(semantic, 3),
        "recency": round(recency, 3),
        "engagement": round(engagement, 3),
        "authority": authority,
        "composite": round(composite * authority, 4),
    }


def get_top_picks(articles, audience, all_articles=None, n=3):
    profiler = get_profiler(all_articles)

    candidates = [a for a in articles if audience in a.get("audiences", [])]
    if not candidates:
        return []

    scored = []
    for art in candidates:
        score, breakdown = _pick_score(art, audience, profiler)
        scored.append((art, score, breakdown))

    scored.sort(key=lambda x: x[1], reverse=True)
    return [(art, breakdown) for art, _, breakdown in scored[:n]]
