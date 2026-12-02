from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from db import database
from report import REPORTS_DIR, render_report

app = FastAPI(title="Shop report API")


@app.get("/health")
def health():
    return {"status": "ok"}


def report_link(report_id):
    return f"/reports/{report_id}/file"


def get_report(report_id: UUID):
    with database() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY, path TEXT NOT NULL, created_at TEXT NOT NULL
            )
        """)
        record = db.execute("SELECT * FROM reports WHERE id = ?", (str(report_id),)).fetchone()
    if record is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return record


@app.post("/reports", status_code=201)
def create_report():
    report_id = uuid4()
    now = datetime.now(timezone.utc)
    path = REPORTS_DIR / f"{report_id}.pdf"
    render_report(path, now.date())
    with database() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY, path TEXT NOT NULL, created_at TEXT NOT NULL
            )
        """)
        db.execute("INSERT INTO reports VALUES (?, ?, ?)", (str(report_id), path.name, now.isoformat()))
    return {"id": str(report_id), "file": report_link(report_id)}


@app.get("/reports/{report_id}")
def report_status(report_id: UUID):
    record = get_report(report_id)
    return {"id": record["id"], "created_at": record["created_at"], "file": report_link(report_id)}


@app.get("/reports/{report_id}/file")
def report_file(report_id: UUID):
    record = get_report(report_id)
    path = REPORTS_DIR / record["path"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Report file not found")
    return FileResponse(path, media_type="application/pdf", filename=path.name)
