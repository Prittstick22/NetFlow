import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager

# Immutable plan + consent + transfer journal (docs/ARCHITECTURE.md).
# A plan's invoices, participants, balances and transfer amounts never change
# after creation; edits create a new plan. Only status columns, approvals and
# transfer signatures move forward.
SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (
    id          TEXT PRIMARY KEY,
    status      TEXT NOT NULL DEFAULT 'proposed'
                CHECK (status IN ('proposed','approved','settling','confirmed','partial','failed')),
    currency    TEXT NOT NULL CHECK (currency = 'USD'),
    payload     TEXT NOT NULL,   -- JSON: participants, balances, metrics
    content_hash TEXT,           -- sha256 of the exact plan contents consent is bound to
    error       TEXT,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS invoices (
    plan_id       TEXT NOT NULL REFERENCES plans(id),
    position      INTEGER NOT NULL,
    invoice_id    TEXT NOT NULL,
    debtor_id     TEXT NOT NULL,
    creditor_id   TEXT NOT NULL,
    amount_minor  INTEGER NOT NULL CHECK (amount_minor > 0),
    PRIMARY KEY (plan_id, invoice_id),
    CHECK (debtor_id <> creditor_id)
);

CREATE TABLE IF NOT EXISTS transfers (
    plan_id       TEXT NOT NULL REFERENCES plans(id),
    id            TEXT NOT NULL,
    position      INTEGER NOT NULL,
    debtor_id     TEXT NOT NULL,
    creditor_id   TEXT NOT NULL,
    amount_minor  INTEGER NOT NULL CHECK (amount_minor > 0),
    status        TEXT NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending','submitted','confirmed','failed','unknown')),
    signature     TEXT,
    last_valid_block_height INTEGER,
    error         TEXT,
    PRIMARY KEY (plan_id, id)
);

CREATE TABLE IF NOT EXISTS approvals (
    plan_id         TEXT NOT NULL REFERENCES plans(id),
    participant_id  TEXT NOT NULL,
    plan_hash       TEXT,
    approved_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    PRIMARY KEY (plan_id, participant_id)
);

CREATE TABLE IF NOT EXISTS settle_requests (
    idempotency_key TEXT PRIMARY KEY,
    plan_id         TEXT NOT NULL REFERENCES plans(id),
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TRIGGER IF NOT EXISTS plans_payload_immutable
BEFORE UPDATE OF id, currency, payload, content_hash, created_at ON plans
BEGIN SELECT RAISE(ABORT, 'plan contents are immutable'); END;

CREATE TRIGGER IF NOT EXISTS plans_no_delete
BEFORE DELETE ON plans
BEGIN SELECT RAISE(ABORT, 'plans cannot be deleted'); END;

CREATE TRIGGER IF NOT EXISTS invoices_immutable
BEFORE UPDATE ON invoices
BEGIN SELECT RAISE(ABORT, 'invoices are immutable'); END;

CREATE TRIGGER IF NOT EXISTS invoices_no_delete
BEFORE DELETE ON invoices
BEGIN SELECT RAISE(ABORT, 'invoices cannot be deleted'); END;

CREATE TRIGGER IF NOT EXISTS transfers_amounts_immutable
BEFORE UPDATE OF plan_id, id, position, debtor_id, creditor_id, amount_minor ON transfers
BEGIN SELECT RAISE(ABORT, 'transfer amounts and parties are immutable'); END;

CREATE TRIGGER IF NOT EXISTS transfers_no_delete
BEFORE DELETE ON transfers
BEGIN SELECT RAISE(ABORT, 'transfers cannot be deleted'); END;

-- A journaled signature is never overwritten or cleared: an unknown broadcast
-- must be reconciled against the chain, not re-signed.
CREATE TRIGGER IF NOT EXISTS transfers_signature_write_once
BEFORE UPDATE OF signature ON transfers
WHEN OLD.signature IS NOT NULL AND (NEW.signature IS NULL OR NEW.signature <> OLD.signature)
BEGIN SELECT RAISE(ABORT, 'transfer signature is write-once'); END;

CREATE TRIGGER IF NOT EXISTS approvals_immutable
BEFORE UPDATE ON approvals
BEGIN SELECT RAISE(ABORT, 'approvals are immutable'); END;
"""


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

# Columns added after #12 shipped; added in place for existing local databases.
_ADDED_COLUMNS = {
    "plans": {"content_hash": "TEXT", "error": "TEXT"},
    "transfers": {"last_valid_block_height": "INTEGER", "error": "TEXT"},
    "approvals": {"plan_hash": "TEXT"},
}


def initialise():
    with connection() as db:
        db.execute("PRAGMA journal_mode=WAL").fetchone()
        for table, columns in _ADDED_COLUMNS.items():
            existing = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
            if existing:
                for name, kind in columns.items():
                    if name not in existing:
                        db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
        db.executescript(SCHEMA)
