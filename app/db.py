"""Деректер қорымен жұмыс: өндірісте PostgreSQL, тесттерде SQLite."""
import os
import sqlite3
import time
import logging
from contextlib import contextmanager

log = logging.getLogger("uptime.db")

SCHEMA_PG = [
    """CREATE TABLE IF NOT EXISTS targets (
        id SERIAL PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        url VARCHAR(500) NOT NULL UNIQUE,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS checks (
        id SERIAL PRIMARY KEY,
        target_id INTEGER NOT NULL REFERENCES targets(id) ON DELETE CASCADE,
        status_code INTEGER,
        latency_ms REAL,
        is_up BOOLEAN NOT NULL,
        error VARCHAR(200),
        checked_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    "CREATE INDEX IF NOT EXISTS idx_checks_target ON checks(target_id, checked_at)",
]

SCHEMA_SQLITE = [
    s.replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
    for s in SCHEMA_PG
]


def database_url():
    return os.getenv("DATABASE_URL", "sqlite:///uptime.db")


def is_postgres():
    return database_url().startswith(("postgres://", "postgresql://"))


def _connect():
    url = database_url()
    if is_postgres():
        import psycopg2  # өндірістік тәуелділік, тесттерде қажет емес
        return psycopg2.connect(url, connect_timeout=3)
    conn = sqlite3.connect(url.replace("sqlite:///", "", 1))
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _sql(query):
    """psycopg2 %s қолданады, sqlite3 — ?."""
    return query if is_postgres() else query.replace("%s", "?")


@contextmanager
def connection():
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def query(sql, params=(), fetch="all"):
    """SQL орындап, нәтижені dict тізімі ретінде қайтарады."""
    with connection() as conn:
        cur = conn.cursor()
        cur.execute(_sql(sql), params)
        if fetch is None:
            return cur.rowcount
        cols = [c[0] for c in cur.description] if cur.description else []
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        if fetch == "one":
            return rows[0] if rows else None
        return rows


def insert(sql, params=()):
    """INSERT орындап, жаңа жолдың id-ін қайтарады."""
    with connection() as conn:
        cur = conn.cursor()
        if is_postgres():
            cur.execute(_sql(sql + " RETURNING id"), params)
            return cur.fetchone()[0]
        cur.execute(_sql(sql), params)
        return cur.lastrowid


def ping():
    query("SELECT 1 AS ok", fetch="one")
    return True


def init_db(retries=10, delay=2):
    """Кестелерді құрады; ДҚ әлі көтерілмеген болса, қайталап көреді."""
    schema = SCHEMA_PG if is_postgres() else SCHEMA_SQLITE
    for attempt in range(1, retries + 1):
        try:
            with connection() as conn:
                cur = conn.cursor()
                for stmt in schema:
                    cur.execute(stmt)
            log.info("database schema ready")
            return
        except Exception as exc:  # noqa: BLE001
            log.warning("db not ready (attempt %d/%d): %s", attempt, retries, exc)
            if attempt == retries:
                raise
            time.sleep(delay)
