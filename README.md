# Shop sales report generator

A FastAPI service that queries SQLite, renders an A4 PDF with Playwright Chromium, and stores the file on disk. Clients receive a report ID and a download link. The project uses the assignment's shop dataset with 200 synthetic orders, six products, and order dates covering the last 30 days. Amounts are stored as integer US cents. Report dates and daily reuse use UTC.

## Setup

From the repository folder, using Python 3.10+ and SQLite 3.35+:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
PLAYWRIGHT_BROWSERS_PATH=0 python -m playwright install chromium
python seed.py
python -m uvicorn main:app
```

Verification returned 200 orders after each of two seed runs. The seed replaces the synthetic orders in a transaction and leaves report records intact. Run `python report_data.py` for the summary JSON or `python report.py` for a standalone `reports/test.pdf`. [Playwright installation and system requirements](https://playwright.dev/python/docs/intro)

## Generate and download

With the server running, use these commands on a fresh database:

```sh
report=$(curl -fsS -X POST http://127.0.0.1:8000/reports)
printf '%s\n' "$report"
file=$(printf '%s' "$report" | python -c 'import json,sys; print(json.load(sys.stdin)["file"])')
curl -fsS "http://127.0.0.1:8000${file%/file}"
curl -fsS -D - "http://127.0.0.1:8000$file" -o my-report.pdf
```

Observed POST response (HTTP 201 in 1.69 seconds):

```json
{"id":"58fc90c1-25bc-44a7-bba0-2ff4bf1af491","file":"/reports/58fc90c1-25bc-44a7-bba0-2ff4bf1af491/file"}
```

Observed GET of the report record:

```json
{"id":"58fc90c1-25bc-44a7-bba0-2ff4bf1af491","created_at":"2026-12-02T16:55:36.650667+00:00","status":"done","file":"/reports/58fc90c1-25bc-44a7-bba0-2ff4bf1af491/file"}
```

The download returned HTTP 200 and `Content-Type: application/pdf`. The file was six A4 pages, all 200 detail rows matched SQLite in order, and the order table header repeated on each page. An unknown report ID returned 404.

I'd move generation out of the synchronous request once render times approach client timeouts or simultaneous users start waiting for other renders.

## Daily reuse

Two simultaneous POST requests returned HTTP 201 and 200, both with the response below. The report directory contained exactly one new PDF. A POST with `{"force":true}` then returned 201 and a new ID.

```json
{"id":"49833b68-3624-493f-bf52-45379dda8ebc","file":"/reports/49833b68-3624-493f-bf52-45379dda8ebc/file"}
```

Daily reuse keeps double clicks and retries from rendering and storing extra copies. A missing duplicate check in an invoice notification job could send the same paid email twice and create extra support work.

## Background generation

Run `python worker.py` in a second terminal with the same virtual environment. Then queue a report:

```sh
curl -i -X POST http://127.0.0.1:8000/reports \
  -H 'Prefer: respond-async' \
  -H 'Content-Type: application/json' \
  -d '{"force":true}'
```

Follow the `Location` header to poll the job. The status moves from `queued` to `running` and then to `done` or `failed`. The completed record contains the file link. The verification request returned 202 in 2.7 ms, and a repeated request without `force` reused the same queued ID. If today's report is already ready, an ordinary request returns its existing link with HTTP 200.

The caller gets control back as soon as the job is stored, and running a separate worker adds job state and recovery to maintain. SQLite retains queued jobs across restarts. A worker can reclaim a running job after a two-minute lease expires.

## Aggregation SQL

`:day` is the UTC report date. The seven-day series includes days with zero orders.

```sql
SELECT COUNT(*) AS total_orders, COALESCE(SUM(amount), 0) AS revenue_cents
FROM orders;

SELECT product, SUM(amount) AS revenue_cents
FROM orders
GROUP BY product
ORDER BY revenue_cents DESC, product ASC
LIMIT 5;

WITH RECURSIVE days(day) AS (
    SELECT date(:day, '-6 days')
    UNION ALL
    SELECT date(day, '+1 day') FROM days WHERE day < date(:day)
)
SELECT days.day, COUNT(orders.id) AS order_count
FROM days LEFT JOIN orders ON orders.created_at = days.day
GROUP BY days.day
ORDER BY days.day;
```

## Sample report

![Page 1 of the generated shop sales report](docs/report-page-1.png)

Generated PDFs and the database are Git-ignored. The executable pipeline was verified with `REPORT_CHROMIUM_SINGLE_PROCESS=1` because this Mac's workspace sandbox blocked Chromium's multiprocess launch. The default uses Chromium's normal launch mode. [Chromium process modes](https://chromium.googlesource.com/chromium/src/+/HEAD/docs/mac/debugging.md)

## Authorship

Codex assisted with the implementation, documentation, and verification. The Git history records the implementation stages under the repository owner's GitHub identity.
