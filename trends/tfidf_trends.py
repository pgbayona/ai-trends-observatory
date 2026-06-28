import re
from sklearn.feature_extraction.text import TfidfVectorizer
from datetime import datetime, timezone
from collections import defaultdict
from bs4 import BeautifulSoup

# Terms so ubiquitous in AI news they carry no signal
NOISE_TERMS = {
    "ai", "artificial", "intelligence", "machine", "learning", "deep", "model",
    "models", "system", "systems", "data", "new", "using", "based", "use",
    "neural", "network", "networks", "llm", "gpt", "language", "large",
    "generative", "tool", "tools", "technology", "tech", "company", "companies",
    "said", "says", "year", "years", "week", "people", "time", "way", "like",
    "just", "make", "making", "need", "help", "work", "world", "include",
    "report", "according", "researchers", "study", "paper", "build", "learn",
    "class", "state", "import", "show", "post", "read", "write", "know",
    "think", "want", "feature", "update", "release", "launch", "version",
    "number", "example", "issue", "point", "level", "case", "place", "part",
    "thing", "result", "problem", "question", "answer", "information",
    "field", "body", "name", "type", "label", "hidden", "node", "block",
    "view", "page", "site", "link", "click", "read", "more", "sign",
    # HTML attribute names that leak through malformed feeds
    "alt", "src", "href", "div", "span", "img", "style", "width", "height",
    "class", "aria", "role", "xmlns", "http", "https",
    # Meta-content words — describe the container, not the topic
    "blog", "post", "article", "newsletter", "episode", "subscribe", "author",
    "editor", "contributor", "published", "written", "read", "share", "comment",
    "continue", "click", "here", "full", "original", "source", "content",
    "introduction", "overview", "summary", "excerpt", "abstract",
}


def _is_noise(term):
    words = term.lower().split()
    # filter if all words are noise, or if it's a repeated-word bigram (e.g. "field field")
    if len(words) == len(set(words)) is False:
        return True
    if len(set(words)) < len(words):   # repeated word
        return True
    return all(w in NOISE_TERMS for w in words)


def _display_name(term):
    # Restore common acronyms that TF-IDF lowercases
    replacements = {
        "ai": "AI", "llm": "LLM", "gpt": "GPT", "rag": "RAG",
        "agi": "AGI", "api": "API", "us": "US", "uk": "UK",
        "eu": "EU", "eff": "EFF", "rlhf": "RLHF", "nlp": "NLP",
    }
    words = term.split()
    fixed = [replacements.get(w.lower(), w.capitalize()) for w in words]
    return " ".join(fixed)


def _recency_score(published_at_str):
    if not published_at_str:
        return 0
    try:
        dt = datetime.fromisoformat(published_at_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        days_old = (datetime.now(timezone.utc) - dt).total_seconds() / 86400
        return max(0.0, 1.0 - days_old / 30.0)
    except Exception:
        return 0


def extract_tfidf_trends(articles, n_trends=8, min_articles=3):
    if len(articles) < 10:
        return []

    def clean(text):
        try:
            text = BeautifulSoup(text, "lxml").get_text(separator=" ")
        except Exception:
            text = re.sub(r"<[^>]+>", " ", text, flags=re.DOTALL)
        text = re.sub(r"https?://\S+", " ", text)
        text = re.sub(r"[^\w\s\-]", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    # Use title + first 200 chars of summary as the document
    texts = [
        clean(f"{a['title']} {(a.get('summary') or '')[:200]}")
        for a in articles
    ]

    vectorizer = TfidfVectorizer(
        max_features=600,
        stop_words="english",
        ngram_range=(2, 3),   # bigrams + trigrams only — phrases carry real signal
        min_df=2,
        max_df=0.40,
        sublinear_tf=True,
    )

    try:
        tfidf_matrix = vectorizer.fit_transform(texts)
    except ValueError:
        return []

    feature_names = vectorizer.get_feature_names_out()
    valid_terms = [t for t in feature_names if not _is_noise(t) and len(t) > 6]

    # For each valid term, collect articles that contain it
    texts_lower = [t.lower() for t in texts]
    term_articles = defaultdict(list)
    for term in valid_terms:
        tl = term.lower()
        for i, text in enumerate(texts_lower):
            if tl in text:
                term_articles[term].append(articles[i])

    # Score each term: article count + recency boost
    def term_score(arts):
        recency = sum(_recency_score(a.get("published_at")) for a in arts[:5])
        return len(arts) + recency

    candidates = [
        (term, arts)
        for term, arts in term_articles.items()
        if len(arts) >= min_articles
    ]
    candidates.sort(key=lambda x: term_score(x[1]), reverse=True)

    # Greedily select non-overlapping clusters
    selected = []
    used_urls = set()

    for term, arts in candidates:
        art_urls = {a["url"] for a in arts}
        overlap = len(art_urls & used_urls) / len(art_urls) if art_urls else 1
        if overlap < 0.55:
            sorted_arts = sorted(
                arts,
                key=lambda a: _recency_score(a.get("published_at")),
                reverse=True,
            )
            selected.append({
                "name": _display_name(term.replace("-", " ")),
                "count": len(arts),
                "score": term_score(arts),
                "articles": sorted_arts,
                "organic": True,
            })
            used_urls |= art_urls

        if len(selected) >= n_trends:
            break

    return selected
