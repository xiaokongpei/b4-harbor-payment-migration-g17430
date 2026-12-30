"""Durable connections for a single settlement file."""
import sqlite3
from contextlib import contextmanager


def init_db(db):
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript("""
    CREATE TABLE IF NOT EXISTS journal(
        seq INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT UNIQUE NOT NULL,
        day TEXT NOT NULL, currency TEXT NOT NULL, amount REAL NOT NULL,
        parent TEXT REFERENCES journal(event)
    );
    CREATE INDEX IF NOT EXISTS by_parent ON journal(parent);
    CREATE INDEX IF NOT EXISTS by_day ON journal(day,currency);
    """)


@contextmanager
def connection(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
    finally:
        db.close()


@contextmanager
def atomic(db):
    db.execute('BEGIN IMMEDIATE')
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise
