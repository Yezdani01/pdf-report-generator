import os
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

from db import DATA_DIR
from report_data import get_report_data

REPORTS_DIR = DATA_DIR / "reports"
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")

STYLE = """
@page { size: A4; margin: 15mm 16mm; }
* { box-sizing: border-box; }
body { margin: 0; color: #173044; font: 10pt Arial, sans-serif; }
header { border-top: 5px solid #087b79; padding-top: 12pt; margin-bottom: 16pt; }
h1 { font-size: 31pt; letter-spacing: -.8pt; margin: 0 0 4pt; }
p { margin: 0; color: #41586a; line-height: 1.45; }
.metrics { display: flex; gap: 12pt; margin-bottom: 16pt; }
.metric { flex: 1; padding: 10pt 13pt; background: #e9f5f4; border-left: 3px solid #087b79; }
.label { font-size: 9pt; color: #294f5c; }
.value { margin-top: 2pt; font-size: 22pt; font-weight: bold; color: #173044; }
.summary { display: grid; grid-template-columns: 1fr 1fr; gap: 15pt; break-inside: avoid; }
h2 { font-size: 14pt; margin: 0 0 6pt; break-after: avoid; }
table { width: 100%; border-collapse: collapse; margin-bottom: 13pt; }
thead { display: table-header-group; }
th, td { padding: 3.5pt 6pt; text-align: left; border-bottom: 1px solid #d9e4ea; }
th { background: #163649; color: white; font-size: 9pt; }
td { overflow-wrap: anywhere; }
tr { break-inside: avoid; }
tbody tr:nth-child(even) { background: #f2f7fa; }
.amount { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
"""


def money(cents: int) -> str:
    return f"${cents // 100:,}.{cents % 100:02d}"


def table(title, columns, rows):
    heading = "".join(f"<th>{escape(label)}</th>" for label in columns[:-1])
    heading += f'<th class="amount">{escape(columns[-1])}</th>'
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row[:-1])
        + f'<td class="amount">{escape(str(row[-1]))}</td></tr>'
        for row in rows
    )
    return f"<h2>{title}</h2><table><thead><tr>{heading}</tr></thead><tbody>{body}</tbody></table>"


def build_html(today: date) -> str:
    data = get_report_data(today)
    top = table("Top 5 products", ("Product", "Revenue"), [
        (row["product"], money(row["revenue_cents"])) for row in data["top_products"]
    ])
    days = table("Orders in the last 7 days", ("Date (UTC)", "Orders"), [
        (row["day"], row["order_count"]) for row in data["daily_orders"]
    ])
    details = table("Order detail", ("ID", "Customer", "Product", "Date (UTC)", "Amount"), [
        (row["id"], row["customer"], row["product"], row["created_at"], money(row["amount"]))
        for row in data["orders"]
    ])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Shop Sales Report</title>
<style>{STYLE}</style></head><body>
<header><h1>Shop sales report</h1>
<p>Generated {today:%d %B %Y} (UTC) &middot; Amounts in USD</p></header>
<section class="metrics">
  <div class="metric"><div class="label">Total orders</div><div class="value">{data['total_orders']:,}</div></div>
  <div class="metric"><div class="label">Total revenue</div><div class="value">{money(data['revenue_cents'])}</div></div>
</section>
<div class="summary"><section>{top}</section><section>{days}</section></div>
<section>{details}</section>
</body></html>"""


def render_report(path: Path, today: date) -> None:
    html = build_html(today)
    path.parent.mkdir(parents=True, exist_ok=True)
    args = ["--single-process"] if os.environ.get("REPORT_CHROMIUM_SINGLE_PROCESS") == "1" else []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, timeout=15_000, args=args)
        try:
            page = browser.new_page(java_script_enabled=False)
            page.set_content(html, wait_until="load", timeout=10_000)
            page.pdf(path=path, format="A4", print_background=True, prefer_css_page_size=True)
        finally:
            browser.close()


if __name__ == "__main__":
    path = REPORTS_DIR / "test.pdf"
    render_report(path, datetime.now(timezone.utc).date())
    print(path)
