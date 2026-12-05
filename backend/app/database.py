import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager

@contextmanager
def connection():
    path = Path(os.getenv("DATABASE_PATH", "/storage/netflow.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db
    finally:
        db.close()

def initialise():
    with connection() as db:
        db.execute("PRAGMA journal_mode=WAL").fetchone()
