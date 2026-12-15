"""Database connection management and schema initialization.

Provides SQLite connection helpers and automatic schema creation for all
tables used by the Math Test Generator application. Uses WAL journal mode
for better concurrent read performance and enables foreign key enforcement.

The database file location defaults to ``backend/math_tests.db`` but can
be overridden with the ``DATABASE_PATH`` environment variable.
"""

import sqlite3
import os
from contextlib import contextmanager

# Resolve the database file path.  Defaults to ``math_tests.db`` in the
# project's ``backend/`` directory; override via DATABASE_PATH env var.
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(os.path.dirname(__file__), "..", "math_tests.db"))


def get_connection() -> sqlite3.Connection:
    """Open a new SQLite connection with recommended pragmas.

    Configures:
    - ``row_factory = sqlite3.Row`` so query results support dict-style access.
    - WAL journal mode for improved read concurrency.
    - Foreign key enforcement (disabled by default in SQLite).
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_db():
    """Context manager that yields a database connection.

    Automatically commits on success, rolls back on exception, and
    always closes the connection when the block exits.

    Usage::

        with get_db() as conn:
            conn.execute("INSERT INTO ...")
    """
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create all application tables if they do not already exist.

    Called once at application startup (via FastAPI's ``on_event("startup")``).
    Also runs safe migrations (ALTER TABLE) to add columns that were
    introduced in later versions without dropping existing data.
    """
    with get_db() as conn:
        # ---- Core math test tables ----
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_name TEXT NOT NULL,
                age INTEGER NOT NULL,
                grade_level INTEGER NOT NULL,
                num_questions INTEGER NOT NULL,
                score INTEGER DEFAULT 0,
                total_questions INTEGER DEFAULT 0,
                completed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                test_id INTEGER NOT NULL,
                question_text TEXT NOT NULL,
                correct_answer REAL NOT NULL,
                student_answer REAL,
                is_correct INTEGER,
                operation TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                correct_equation TEXT,
                student_equation TEXT,
                equation_correct INTEGER,
                FOREIGN KEY (test_id) REFERENCES tests(id) ON DELETE CASCADE
            );

            -- Migration: add equation columns if they don't exist yet
        """)

        # Add equation columns to existing tables (safe to run multiple times)
        for col, col_type in [
            ("correct_equation", "TEXT"),
            ("student_equation", "TEXT"),
            ("equation_correct", "INTEGER"),
        ]:
            try:
                conn.execute(
                    f"ALTER TABLE questions ADD COLUMN {col} {col_type}"
                )
            except sqlite3.OperationalError:
                pass  # Column already exists

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS spelling_tests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_name TEXT NOT NULL,
                age INTEGER NOT NULL,
                grade_level INTEGER NOT NULL,
                num_words INTEGER NOT NULL,
                score INTEGER DEFAULT 0,
                total_words INTEGER DEFAULT 0,
                completed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS spelling_words (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                test_id INTEGER NOT NULL,
                word TEXT NOT NULL,
                hint TEXT,
                difficulty TEXT NOT NULL,
                student_answer TEXT,
                is_correct INTEGER,
                FOREIGN KEY (test_id) REFERENCES spelling_tests(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS allowance_bills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_name TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                earned_amount REAL NOT NULL DEFAULT 0.0,
                adjustment REAL NOT NULL DEFAULT 0.0,
                total_due REAL NOT NULL DEFAULT 0.0,
                paid INTEGER NOT NULL DEFAULT 0,
                paid_at TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS allowance_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_name TEXT NOT NULL,
                bill_id INTEGER,
                transaction_type TEXT NOT NULL,
                amount REAL NOT NULL,
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bill_id) REFERENCES allowance_bills(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_questions_test_id ON questions(test_id);
            CREATE INDEX IF NOT EXISTS idx_spelling_words_test_id ON spelling_words(test_id);
            CREATE INDEX IF NOT EXISTS idx_allowance_transactions_bill_id ON allowance_transactions(bill_id);
            CREATE INDEX IF NOT EXISTS idx_allowance_bills_period ON allowance_bills(period_start, period_end);
        """)
