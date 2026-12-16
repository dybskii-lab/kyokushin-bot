# -*- coding: utf-8 -*-
"""Хранение данных: SQLite (прогресс учеников и настройки напоминаний)."""
import sqlite3
import os

DB_PATH = os.environ.get("DB_PATH", "kyokushin.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                reminder_time TEXT,
                reminder_enabled INTEGER DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS progress (
                user_id INTEGER,
                item_id TEXT,
                learned INTEGER DEFAULT 0,
                learned_at TEXT,
                PRIMARY KEY (user_id, item_id)
            )
            """
        )


def upsert_user(user_id, username=None, first_name=None):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (user_id, username, first_name)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = COALESCE(excluded.username, username),
                first_name = COALESCE(excluded.first_name, first_name)
            """,
            (user_id, username, first_name),
        )


def get_user(user_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else None


def set_reminder(user_id, time_str):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (user_id, reminder_time, reminder_enabled)
            VALUES (?, ?, 1)
            ON CONFLICT(user_id) DO UPDATE SET
                reminder_time = excluded.reminder_time,
                reminder_enabled = 1
            """,
            (user_id, time_str),
        )


def disable_reminder(user_id):
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET reminder_enabled = 0 WHERE user_id = ?",
            (user_id,),
        )


def get_reminder_users():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT user_id, reminder_time FROM users "
            "WHERE reminder_enabled = 1 AND reminder_time IS NOT NULL"
        ).fetchall()
        return [dict(r) for r in rows]


def set_progress(user_id, item_id, learned=True):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO progress (user_id, item_id, learned, learned_at)
            VALUES (?, ?, ?, datetime('now'))
            ON CONFLICT(user_id, item_id) DO UPDATE SET
                learned = excluded.learned,
                learned_at = excluded.learned_at
            """,
            (user_id, item_id, 1 if learned else 0),
        )


def get_progress(user_id):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT item_id, learned FROM progress WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        return {r["item_id"]: bool(r["learned"]) for r in rows}
