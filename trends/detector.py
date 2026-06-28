import re
import yaml
from pathlib import Path
from datetime import datetime, timezone

NEWS_TYPES = {"newsletter", "international", "hackernews", "analysis"}
RESEARCH_TYPES = {"arxiv", "research"}

def _load_config():
    path = Path(__file__).parent.parent / "config.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


def _recency_score(published_at_str):
    if not published_at_str:
        return 0
    try:
        dt = datetime.fromisoformat(published_at_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        days_old = (datetime.now(timezone.utc) - dt).total_seconds() / 86400
        return max(0, 1 - days_old / 30)
    except Exception:
        return 0


def _score_articles(articles, topics):
    results = []
    for topic in topics:
        kw_list = [k.lower() for k in topic["keywords"]]
        patterns = [re.compile(r"\b" + re.escape(kw) + r"\b") for kw in kw_list]
        matched = []
        for art in articles:
            text = f"{art['title']} {art.get('summary', '')}".lower()
            hits = sum(1 for p in patterns if p.search(text))
            if hits > 0:
                matched.append((hits, art))

        if not matched:
            continue

        matched.sort(key=lambda x: (x[0], _recency_score(x[1].get("published_at"))), reverse=True)
        all_articles = [a for _, a in matched]
        recency_boost = sum(_recency_score(a.get("published_at")) for a in all_articles[:3])

        results.append({
            "name": topic["name"],
            "count": len(matched),
            "score": len(matched) + recency_boost,
            "articles": all_articles,
        })

    results.sort(key=lambda x: x["score"], reverse=True)
    return results


def detect_news_trends(articles, top_n=12):
    config = _load_config()
    topics = config.get("news_trend_topics", [])
    news_articles = [a for a in articles if a.get("source_type") in NEWS_TYPES]
    return _score_articles(news_articles, topics)[:top_n]


def detect_research_trends(articles, top_n=7):
    config = _load_config()
    topics = config.get("research_trend_topics", [])
    research_articles = [a for a in articles if a.get("source_type") in RESEARCH_TYPES]
    return _score_articles(research_articles, topics)[:top_n]
