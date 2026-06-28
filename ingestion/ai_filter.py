import re
import yaml
from pathlib import Path

def _load_keywords():
    config_path = Path(__file__).parent.parent / "config.yaml"
    with open(config_path) as f:
        config = yaml.safe_load(f)
    return [k.lower() for k in config.get("ai_filter", {}).get("keywords", [])]


def is_ai_related(title, summary=""):
    keywords = _load_keywords()
    if not keywords:
        return True
    # Pad with spaces so " AI " matches even at start/end of string
    text = f" {title} {summary or ''} ".lower()
    return any(kw in text for kw in keywords)
