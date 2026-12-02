import logging
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from db import database
from report import REPORTS_DIR, render_report

logger = logging.getLogger(__name__)
LEASE = timedelta(minutes=2)


def init_reports():
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY, path TEXT NOT NULL, created_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'done', started_at TEXT, claim_token TEXT
            )
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(reports)")}
        for name, definition in {
            "status": "TEXT NOT NULL DEFAULT 'done'",
            "started_at": "TEXT",
            "claim_token": "TEXT",
        }.items():
            if name not in columns:
                db.execute(f"ALTER TABLE reports ADD COLUMN {name} {definition}")


def reserve_report(force: bool):
    now = datetime.now(timezone.utc)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if not force:
            records = db.execute("""
                SELECT * FROM reports
                WHERE created_at >= ? AND created_at < ? AND status != 'failed'
                ORDER BY created_at DESC, id
            """, (start_of_day.isoformat(), (start_of_day + timedelta(days=1)).isoformat()))
            for record in records.fetchall():
                if record["status"] != "done" or (REPORTS_DIR / record["path"]).is_file():
                    return record, False
                db.execute("UPDATE reports SET status = 'failed' WHERE id = ?", (record["id"],))
        report_id = str(uuid4())
        record = db.execute("""
            INSERT INTO reports (id, path, created_at, status)
            VALUES (?, ?, ?, 'queued')
            RETURNING *
        """, (report_id, f"{report_id}.pdf", now.isoformat())).fetchone()
        return record, True


def get_report(report_id: str):
    with database() as db:
        return db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()


def run_one(report_id: str | None = None) -> bool:
    now = datetime.now(timezone.utc)
    token = str(uuid4())
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        record = db.execute("""
            UPDATE reports SET status = 'running', started_at = :now, claim_token = :token
            WHERE id = (
                SELECT id FROM reports
                WHERE (:id IS NULL OR id = :id)
                  AND (status = 'queued' OR (status = 'running' AND started_at <= :expired))
                ORDER BY created_at ASC, id LIMIT 1
            )
            RETURNING *
        """, {
            "id": report_id, "now": now.isoformat(),
            "expired": (now - LEASE).isoformat(), "token": token,
        }).fetchone()
    if record is None:
        return False

    target = REPORTS_DIR / record["path"]
    temp = target.with_suffix(f".{token}.tmp")
    try:
        render_report(temp, date.fromisoformat(record["created_at"][:10]))
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute("""
                UPDATE reports SET status = 'done', claim_token = NULL
                WHERE id = ? AND claim_token = ?
            """, (record["id"], token))
            if changed.rowcount:
                temp.replace(target)
    except Exception:
        logger.exception("Report %s failed", record["id"])
        with database() as db:
            db.execute("""
                UPDATE reports SET status = 'failed', claim_token = NULL
                WHERE id = ? AND claim_token = ?
            """, (record["id"], token))
    finally:
        temp.unlink(missing_ok=True)
    return True
