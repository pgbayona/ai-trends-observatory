import re
import html as html_module
from .taxonomy import get_audience_keywords, get_audience_allowed_sources, AUDIENCES

_keywords = None
_allowed_sources = None


def _get_keywords():
    global _keywords
    if _keywords is None:
        _keywords = get_audience_keywords()
    return _keywords


def _get_allowed_sources():
    global _allowed_sources
    if _allowed_sources is None:
        _allowed_sources = get_audience_allowed_sources()
    return _allowed_sources


def _clean(text):
    text = html_module.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def score_text(title, summary="", source=None):
    text = f"{_clean(title)} {_clean(summary)}".lower()
    keywords = _get_keywords()
    allowed_sources = _get_allowed_sources()

    scores = {}
    for audience, kw_list in keywords.items():
        # If this audience has a source allowlist and the source isn't in it, skip
        if source and allowed_sources.get(audience):
            if source not in allowed_sources[audience]:
                scores[audience] = 0.0
                continue
        hits = sum(
            1 for kw in kw_list
            if re.search(r"\b" + re.escape(kw.lower()) + r"\b", text)
        )
        scores[audience] = round(hits / max(len(kw_list), 1), 4)

    audiences = [a for a in AUDIENCES if scores.get(a, 0) > 0.01]

    # If no keyword match, fall back to all audiences that allow this source
    if not audiences and source:
        audiences = [a for a in AUDIENCES if source in allowed_sources.get(a, set())]

    return audiences, scores
