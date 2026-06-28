import yaml
from pathlib import Path
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from ingestion.sources import run_all
from db.queries import init_db


def load_config():
    path = Path(__file__).parent.parent / "config.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


def start():
    init_db()
    config = load_config()
    interval = config.get("scheduler", {}).get("interval_minutes", 180)

    print(f"Running initial fetch ...")
    run_all()

    scheduler = BlockingScheduler()
    scheduler.add_job(
        run_all,
        trigger=IntervalTrigger(minutes=interval),
        id="fetch_all",
        name="Fetch all sources",
        replace_existing=True,
    )

    print(f"Scheduler started — fetching every {interval} minutes.")
    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("Scheduler stopped.")
