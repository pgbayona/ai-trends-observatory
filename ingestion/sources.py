import yaml
from pathlib import Path
from .rss_fetcher import fetch_all_rss
from .web_scraper import fetch_all_scraped
from .hackernews import fetch_hackernews
from .substack_scraper import fetch_all_substack


def load_config():
    path = Path(__file__).parent.parent / "config.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


def run_all():
    config = load_config()
    sources = config["sources"]
    lookback_days = config.get("lookback_days", 30)
    total = 0

    total += fetch_all_rss(sources.get("rss", []), lookback_days=lookback_days)
    total += fetch_all_rss(sources.get("international_rss", []), lookback_days=lookback_days)
    total += fetch_all_scraped(sources.get("web_scrape", []))
    total += fetch_all_substack(lookback_days)

    hn_cfg = sources.get("hackernews", {})
    total += fetch_hackernews(
        hn_cfg.get("keywords", []),
        hn_cfg.get("max_items", 200),
        hn_cfg.get("lookback_days", lookback_days),
    )

    print(f"\n=== Total items ingested: {total} ===")
    return total
