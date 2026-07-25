"""
database.py
------------
Thin SQLite persistence layer for the Job Scheduler.

The database is the source of truth for job data (so jobs survive a
server restart). The in-memory heap in scheduler.py is what makes
"find the highest priority job" fast (O(log n)) instead of having to
sort every job on every request.
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "jobs.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create the jobs table if it doesn't already exist."""
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            name         TEXT    NOT NULL,
            priority     INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 10),
            status       TEXT    NOT NULL DEFAULT 'waiting'
                                 CHECK (status IN ('waiting', 'processed')),
            seq          INTEGER NOT NULL,
            created_at   TEXT    NOT NULL,
            processed_at TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def _now():
    return datetime.now(timezone.utc).isoformat()


def insert_job(name: str, priority: int, seq: int) -> sqlite3.Row:
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO jobs (name, priority, status, seq, created_at) "
        "VALUES (?, ?, 'waiting', ?, ?)",
        (name, priority, seq, _now()),
    )
    conn.commit()
    job = conn.execute("SELECT * FROM jobs WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    return job


def get_waiting_jobs():
    """All waiting jobs, highest priority first, oldest-first among ties."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM jobs WHERE status = 'waiting' "
        "ORDER BY priority DESC, seq ASC"
    ).fetchall()
    conn.close()
    return rows


def get_processed_jobs(limit: int = 50):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM jobs WHERE status = 'processed' "
        "ORDER BY processed_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return rows


def get_job(job_id: int):
    conn = get_connection()
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    conn.close()
    return row


def mark_processed(job_id: int):
    conn = get_connection()
    conn.execute(
        "UPDATE jobs SET status = 'processed', processed_at = ? WHERE id = ?",
        (_now(), job_id),
    )
    conn.commit()
    conn.close()


def update_priority(job_id: int, new_priority: int):
    conn = get_connection()
    conn.execute(
        "UPDATE jobs SET priority = ? WHERE id = ?",
        (new_priority, job_id),
    )
    conn.commit()
    conn.close()


def max_seq() -> int:
    conn = get_connection()
    row = conn.execute("SELECT MAX(seq) AS m FROM jobs").fetchone()
    conn.close()
    return row["m"] if row and row["m"] is not None else -1
