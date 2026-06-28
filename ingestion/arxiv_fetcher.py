import httpx
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from classifier.scorer import score_text
from db.queries import insert_article

ARXIV_API = "https://export.arxiv.org/api/query"
NS = {"atom": "http://www.w3.org/2005/Atom"}


def fetch_arxiv(categories, max_results=500, lookback_days=30):
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    cat_query = " OR ".join(f"cat:{c}" for c in categories)

    print(f"[arXiv] Fetching papers from last {lookback_days} days ...")
    count = 0
    batch = 100
    start = 0
    stop_early = False

    while start < max_results and not stop_early:
        params = {
            "search_query": cat_query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": min(batch, max_results - start),
            "start": start,
        }
        try:
            resp = httpx.get(ARXIV_API, params=params, timeout=30)
            root = ET.fromstring(resp.text)
        except Exception as e:
            print(f"[arXiv] Error at offset {start}: {e}")
            break

        entries = root.findall("atom:entry", NS)
        if not entries:
            break

        for entry in entries:
            published_raw = entry.findtext("atom:published", namespaces=NS)
            published_at = datetime.now(timezone.utc)
            if published_raw:
                try:
                    published_at = datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
                except Exception:
                    pass

            if published_at < cutoff:
                stop_early = True
                break

            title = (entry.findtext("atom:title", namespaces=NS) or "").strip().replace("\n", " ")
            link_el = entry.find("atom:id", NS)
            link = link_el.text.strip() if link_el is not None else ""
            summary = (entry.findtext("atom:summary", namespaces=NS) or "").strip().replace("\n", " ")

            if not title or not link:
                continue

            audiences, scores = score_text(title, summary)
            insert_article(title, link, summary, "arXiv", "arxiv", published_at, audiences, scores)
            count += 1

        start += len(entries)
        if len(entries) < batch:
            break

    print(f"[arXiv] {count} papers ingested")
    return count
