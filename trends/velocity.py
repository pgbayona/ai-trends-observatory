import re
from datetime import datetime, timedelta, timezone

# Curated signal terms across WTO mandate areas — specific enough to be meaningful
SIGNAL_TERMS = [
    # AI models & capabilities
    "ChatGPT", "GPT-4", "Claude", "Gemini", "DeepSeek", "Grok", "LLaMA",
    "generative AI", "large language model", "AI agent", "agentic AI",
    "multimodal", "foundation model", "reasoning model",
    # AI policy & governance
    "EU AI Act", "AI regulation", "AI governance", "AI safety",
    "AI liability", "AI standards", "algorithmic accountability",
    # Trade & WTO
    "export controls", "chip ban", "semiconductor", "digital trade",
    "trade policy", "tariff", "WTO", "data localization",
    "data sovereignty", "tech decoupling",
    # IP & legal
    "AI copyright", "training data", "WIPO", "fair use",
    # Labour & economy
    "automation", "AI jobs", "workforce", "layoffs", "productivity",
    # Development & access
    "Global South", "digital divide", "AI access",
    # Trade disputes & geopolitics
    "Trump", "trade war", "protectionism", "digital services tax",
    "WTO reform", "dispute settlement", "TRIPS", "subsidy",
    "Section 301", "China tariff", "sanctions", "tech nationalism",
    # WTO mandate areas
    "e-commerce", "trade facilitation", "market access",
    "carbon border", "fisheries", "food security", "agriculture",
    "government procurement", "GATS", "supply chain",
    "Aid for Trade", "MSME", "CPTPP", "RCEP",
]


def _parse_dt(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _count_hits(articles, pattern):
    return sum(
        1 for a in articles
        if pattern.search(f"{a.get('title','')} {a.get('summary','')}".lower())
    )


def compute_velocity(articles, recent_days=7, total_days=30):
    """
    Count SIGNAL_TERM mentions in the last recent_days and last total_days.
    Returns list sorted by recent count desc. Only includes terms with recent > 0.
    """
    now = datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(days=recent_days)
    total_cutoff = now - timedelta(days=total_days)

    recent_arts = [a for a in articles if (dt := _parse_dt(a.get("published_at"))) and dt >= recent_cutoff]
    total_arts = [a for a in articles if (dt := _parse_dt(a.get("published_at"))) and dt >= total_cutoff]

    results = []
    for term in SIGNAL_TERMS:
        pattern = re.compile(r"\b" + re.escape(term.lower()))
        r_count = _count_hits(recent_arts, pattern)
        t_count = _count_hits(total_arts, pattern)

        if r_count == 0:
            continue

        results.append({
            "term": term,
            "recent": r_count,
            "total": t_count,
        })

    results.sort(key=lambda x: x["recent"], reverse=True)
    return results
