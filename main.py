import sys
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from db.queries import init_db


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "help"

    if command == "fetch":
        init_db()
        from ingestion.sources import run_all
        run_all()

    elif command == "schedule":
        from scheduler.jobs import start
        start()

    elif command == "dashboard":
        import subprocess
        app_path = ROOT / "dashboard" / "app.py"
        subprocess.run([sys.executable, "-m", "streamlit", "run", str(app_path)])

    elif command == "init":
        init_db()
        print("Database initialised.")

    else:
        print(
            "AI Trends Observatory\n"
            "\nUsage:\n"
            "  python main.py init        — initialise database\n"
            "  python main.py fetch       — run a one-time fetch from all sources\n"
            "  python main.py schedule    — start the scheduler (fetches every 3 hours)\n"
            "  python main.py dashboard   — launch the Streamlit dashboard\n"
        )


if __name__ == "__main__":
    main()
