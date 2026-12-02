import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

DATA_DIR = Path(os.environ.get("REPORT_DATA_DIR", Path(__file__).resolve().parent)).resolve()


@contextmanager
def database():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATA_DIR / "report.db", timeout=15)) as connection:
        connection.row_factory = sqlite3.Row
        with connection:
            yield connection
