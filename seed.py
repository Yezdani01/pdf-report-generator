from datetime import date, datetime, timedelta, timezone
from random import Random

from db import database

PRODUCTS = ("Canvas Tote", "Desk Lamp", "Glass Bottle", "Notebook", "Pen Set", "Travel Mug")
CUSTOMERS = ("Avery", "Indigo", "Jules", "Morgan", "Remy", "Sam", "Taylor")


def seed(today: date) -> int:
    rng = Random(808)
    orders = [
        (
            rng.choice(CUSTOMERS),
            rng.choice(PRODUCTS),
            rng.randint(500, 20_000),
            (today - timedelta(days=rng.randrange(30))).isoformat(),
        )
        for _ in range(200)
    ]
    with database() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY,
                customer TEXT NOT NULL,
                product TEXT NOT NULL,
                amount INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        db.execute("DELETE FROM orders")
        db.executemany(
            "INSERT INTO orders (customer, product, amount, created_at) VALUES (?, ?, ?, ?)",
            orders,
        )
        return db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]


if __name__ == "__main__":
    print(f"Seeded {seed(datetime.now(timezone.utc).date())} orders.")
