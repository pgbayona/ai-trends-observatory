import yaml
from pathlib import Path

_config = None


def _load_config():
    global _config
    if _config is None:
        config_path = Path(__file__).parent.parent / "config.yaml"
        with open(config_path) as f:
            _config = yaml.safe_load(f)
    return _config


def get_audience_keywords():
    config = _load_config()
    return {
        audience: data["keywords"]
        for audience, data in config["audiences"].items()
    }


def get_audience_allowed_sources():
    config = _load_config()
    return {
        audience: set(data.get("allowed_sources", []))
        for audience, data in config["audiences"].items()
    }


AUDIENCES = ["economists", "data", "international", "lawyers"]
