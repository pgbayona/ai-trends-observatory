import re
import time
import httpx
from pytrends.request import TrendReq

# Seeds at the intersection of AI and WTO mandate areas
SEEDS = [
    "AI governance",        # regulation, multilateral frameworks, standards
    "AI trade policy",      # WTO, export controls, digital trade rules
    "AI copyright",         # IP, WIPO, training data rights
    "generative AI",        # current AI landscape, what's emerging
    "AI regulation",        # compliance, EU AI Act, legal frameworks
]

# Tokens that make a rising query relevant to AI + trade/policy/data
_RELEVANT_TOKENS = {
    # AI / models
    "ai", "gpt", "llm", "ml", "model", "neural", "machine", "learning",
    "chatgpt", "claude", "gemini", "openai", "anthropic", "deepseek", "mistral",
    "copilot", "generative", "intelligence", "algorithm", "chatbot",
    "transformer", "diffusion", "multimodal", "agentic", "llama", "grok",
    "deepfake", "synthetic", "prompt", "embedding", "inference", "training",
    # Trade & WTO
    "trade", "wto", "tariff", "tariffs", "export", "import", "digital",
    "customs", "border", "market", "supply", "chain", "multilateral",
    "bilateral", "sanction", "sanctions", "protectionism",
    # Policy & governance
    "regulation", "regulatory", "governance", "policy", "legislation",
    "compliance", "liability", "accountability", "framework", "standard",
    "standards", "treaty", "agreement", "act",
    # IP & data
    "copyright", "patent", "ip", "wipo", "licensing", "data", "privacy",
    "gdpr", "sovereignty", "localization", "protection",
    # Infrastructure
    "chip", "chips", "semiconductor", "gpu", "compute", "cloud",
    "tech", "technology", "software", "platform", "infrastructure",
    # Labour / economy
    "jobs", "workers", "workforce", "automation", "productivity",
    "economy", "economic", "growth", "inequality",
}


def _is_relevant(query: str) -> bool:
    words = set(re.sub(r"[^\w]", " ", query.lower()).split())
    return bool(words & _RELEVANT_TOKENS)


def fetch_google_trends(timeframe="today 3-m"):
    """
    Discover organically rising AI/data search queries via pytrends related_queries().
    Seeds specific AI terms; filters out off-topic results.
    Returns list of dicts: {query, value, is_breakout}, sorted by value desc.
    """
    pytrends = TrendReq(hl="en-US", tz=0, timeout=(10, 30))
    seen = set()
    results = []

    for seed in SEEDS:
        try:
            pytrends.build_payload([seed], timeframe=timeframe, geo="")
            related = pytrends.related_queries()
            rising_df = (related.get(seed) or {}).get("rising")
            if rising_df is not None and not rising_df.empty:
                for _, row in rising_df.iterrows():
                    query = str(row["query"]).strip()
                    if query.lower() in seen or not _is_relevant(query):
                        continue
                    seen.add(query.lower())
                    val = row["value"]
                    is_breakout = isinstance(val, str) and "breakout" in val.lower()
                    numeric = 5000 if is_breakout else int(val)
                    results.append({
                        "query": query,
                        "value": numeric,
                        "is_breakout": is_breakout,
                    })
            time.sleep(4)
        except Exception as e:
            print(f"[Trends] Error on seed '{seed}': {e}")

    results.sort(key=lambda x: x["value"], reverse=True)
    return results[:20]


def fetch_hf_trending(limit=15):
    """
    Fetch trending models from the Hugging Face API.
    Returns list of dicts with id, task, downloads, likes, url.
    """
    try:
        resp = httpx.get(
            "https://huggingface.co/api/models",
            params={
                "sort": "trendingScore",
                "direction": -1,
                "limit": limit,
                "full": "false",
            },
            timeout=12,
        )
        resp.raise_for_status()
        models = resp.json()
        return [
            {
                "id": m.get("id", ""),
                "name": m.get("id", "").split("/")[-1] if "/" in m.get("id", "") else m.get("id", ""),
                "author": m.get("id", "").split("/")[0] if "/" in m.get("id", "") else "",
                "task": (m.get("pipeline_tag") or "").replace("-", " ").title(),
                "downloads": m.get("downloads", 0),
                "likes": m.get("likes", 0),
                "url": f"https://huggingface.co/{m.get('id', '')}",
            }
            for m in models
        ]
    except Exception as e:
        print(f"[HF] Error fetching trending models: {e}")
        return []
