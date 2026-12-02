import json
from datetime import date, datetime, timezone

from db import database

TOTALS_SQL = """
SELECT COUNT(*) AS total_orders, COALESCE(SUM(amount), 0) AS revenue_cents
FROM orders
"""

TOP_SQL = """
SELECT product, SUM(amount) AS revenue_cents
FROM orders
GROUP BY product
ORDER BY revenue_cents DESC, product ASC
LIMIT 5
"""

DAILY_SQL = """
WITH RECURSIVE days(day) AS (
    SELECT date(:day, '-6 days')
    UNION ALL
    SELECT date(day, '+1 day') FROM days WHERE day < date(:day)
)
SELECT days.day, COUNT(orders.id) AS order_count
FROM days LEFT JOIN orders ON orders.created_at = days.day
GROUP BY days.day
ORDER BY days.day
"""

DETAIL_SQL = """
SELECT id, customer, product, amount, created_at
FROM orders
ORDER BY created_at DESC, id ASC
"""


def get_report_data(today: date):
    with database() as db:
        db.execute("BEGIN")
        totals = dict(db.execute(TOTALS_SQL).fetchone())
        return {
            **totals,
            "top_products": [dict(row) for row in db.execute(TOP_SQL)],
            "daily_orders": [dict(row) for row in db.execute(DAILY_SQL, {"day": today.isoformat()})],
            "orders": [dict(row) for row in db.execute(DETAIL_SQL)],
        }


if __name__ == "__main__":
    summary = get_report_data(datetime.now(timezone.utc).date())
    summary.pop("orders")
    print(json.dumps(summary, indent=2))
