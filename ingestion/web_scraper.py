import httpx
from bs4 import BeautifulSoup
from datetime import datetime
from classifier.scorer import score_text
from db.queries import insert_article
from .ai_filter import is_ai_related

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; AITrendsObservatory/1.0)"
}


def _scrape_rundown(name):
    url = "https://www.therundown.ai/"
    resp = httpx.get(url, headers=HEADERS, timeout=20, follow_redirects=True)
    soup = BeautifulSoup(resp.text, "lxml")
    items = []

    for h3 in soup.select("h3"):
        title = h3.get_text(strip=True)
        if not title:
            continue

        link_el = h3.find_parent("a") or h3.find("a")
        if not link_el:
            continue
        link = link_el.get("href", "")
        if not link.startswith("http"):
            link = "https://www.therundown.ai" + link

        summary_el = h3.find_next("p")
        summary = summary_el.get_text(strip=True) if summary_el else ""

        items.append((title, link, summary))

    count = 0
    skipped = 0
    for title, link, summary in items:
        if not is_ai_related(title, summary):
            skipped += 1
            continue
        audiences, scores = score_text(title, summary)
        insert_article(title, link, summary, name, "newsletter", datetime.utcnow(), audiences, scores)
        count += 1

    label = f"{count} items" + (f" ({skipped} filtered)" if skipped else "")
    print(f"[Scrape] {name}: {label}")
    return count


SCRAPERS = {
    "The Rundown AI": _scrape_rundown,
}


def fetch_all_scraped(scrape_configs):
    total = 0
    for cfg in scrape_configs:
        name = cfg["name"]
        if name in SCRAPERS:
            try:
                total += SCRAPERS[name](name)
            except Exception as e:
                print(f"[Scrape] Error fetching {name}: {e}")
    return total
