import sqlite3
import json
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent.parent / "data" / "observatory.db"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_connection():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    with open(SCHEMA_PATH) as f:
        conn.executescript(f.read())
    # migrate: add metadata column if missing
    try:
        conn.execute("ALTER TABLE articles ADD COLUMN metadata TEXT DEFAULT '{}'")
        conn.commit()
    except Exception:
        pass
    conn.close()


def insert_article(title, url, summary, source, source_type, published_at,
                   audiences, scores, metadata=None):
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO articles
                (title, url, summary, source, source_type, published_at,
                 audiences, scores, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title, url, summary, source, source_type,
                published_at.isoformat() if isinstance(published_at, datetime) else published_at,
                json.dumps(audiences),
                json.dumps(scores),
                json.dumps(metadata or {}),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def get_articles(audience=None, source_type=None, limit=50, offset=0):
    conn = get_connection()
    conditions = []
    params = []

    if audience:
        conditions.append("audiences LIKE ?")
        params.append(f'%"{audience}"%')
    if source_type:
        conditions.append("source_type = ?")
        params.append(source_type)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    params += [limit, offset]

    rows = conn.execute(
        f"""
        SELECT * FROM articles
        {where}
        ORDER BY published_at DESC
        LIMIT ? OFFSET ?
        """,
        params,
    ).fetchall()
    conn.close()

    results = []
    for row in rows:
        item = dict(row)
        item["audiences"] = json.loads(item["audiences"])
        item["scores"] = json.loads(item["scores"])
        item["metadata"] = json.loads(item.get("metadata") or "{}")
        results.append(item)
    return results


def get_sources():
    conn = get_connection()
    rows = conn.execute(
        "SELECT DISTINCT source, source_type FROM articles ORDER BY source"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stats():
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
    by_source = conn.execute(
        "SELECT source, COUNT(*) as count FROM articles GROUP BY source ORDER BY count DESC"
    ).fetchall()
    conn.close()
    return {"total": total, "by_source": [dict(r) for r in by_source]}
