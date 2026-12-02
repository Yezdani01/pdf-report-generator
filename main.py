from contextlib import asynccontextmanager
from time import monotonic, sleep
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

from report import REPORTS_DIR
from report_store import get_report, init_reports, reserve_report, run_one


@asynccontextmanager
async def lifespan(_app):
    init_reports()
    yield


app = FastAPI(title="Shop report API", lifespan=lifespan)


class ReportOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    force: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


def report_link(report_id):
    return f"/reports/{report_id}/file"


def lookup(report_id):
    record = get_report(str(report_id))
    if record is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return record


def finish_report(report_id):
    deadline = monotonic() + 55
    while monotonic() < deadline:
        record = lookup(report_id)
        if record["status"] == "done":
            return
        if record["status"] == "failed":
            raise HTTPException(status_code=500, detail="Report generation failed")
        if not run_one(report_id):
            sleep(0.1)
    raise HTTPException(status_code=503, detail="The report is still being generated")


@app.post("/reports", status_code=201, responses={
    200: {"description": "Existing daily report"},
    202: {"description": "Queued for background generation"},
})
def create_report(
    response: Response,
    options: ReportOptions | None = None,
    prefer: str | None = Header(default=None),
):
    record, created = reserve_report(options is not None and options.force)
    report_id = record["id"]
    background = any(part.strip().lower() == "respond-async" for part in (prefer or "").split(","))
    if background and record["status"] != "done":
        url = f"/reports/{report_id}"
        response.status_code = 202
        response.headers["Location"] = url
        response.headers["Preference-Applied"] = "respond-async"
        return {"id": report_id, "status": record["status"], "status_url": url}
    finish_report(report_id)
    response.status_code = 201 if created else 200
    return {"id": report_id, "file": report_link(report_id)}


@app.get("/reports/{report_id}")
def report_status(report_id: UUID):
    record = lookup(report_id)
    return {
        "id": record["id"], "created_at": record["created_at"], "status": record["status"],
        "file": report_link(report_id) if record["status"] == "done" else None,
    }


@app.get("/reports/{report_id}/file")
def report_file(report_id: UUID):
    record = lookup(report_id)
    path = REPORTS_DIR / record["path"]
    if record["status"] != "done" or not path.is_file():
        raise HTTPException(status_code=404, detail="Report file not found")
    return FileResponse(path, media_type="application/pdf", filename=path.name)
