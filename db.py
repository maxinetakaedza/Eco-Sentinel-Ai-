import sqlite3
from pathlib import Path
from datetime import datetime

import bcrypt

DB_PATH = Path("ecosentinel.db")


def _connect():
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA journal_mode=WAL;")
    con.execute("PRAGMA foreign_keys=ON;")
    return con


def init_db():
    with _connect() as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              username TEXT UNIQUE NOT NULL,
              pin_hash BLOB NOT NULL,
              created_at TEXT NOT NULL
            )
            """
        )
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS scans (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id INTEGER NOT NULL,
              created_at TEXT NOT NULL,
              image_path TEXT,
              predicted_class TEXT NOT NULL,
              confidence REAL NOT NULL,
              bin_text TEXT NOT NULL,
              theme TEXT NOT NULL,
              FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )


def create_user(username: str, pin: str) -> int:
    username = username.strip().lower()
    if not username:
        raise ValueError("Username required.")
    if len(pin) < 4:
        raise ValueError("PIN must be at least 4 characters.")

    pin_hash = bcrypt.hashpw(pin.encode("utf-8"), bcrypt.gensalt())
    now = datetime.utcnow().isoformat()

    with _connect() as con:
        cur = con.execute(
            "INSERT INTO users(username, pin_hash, created_at) VALUES(?,?,?)",
            (username, pin_hash, now),
        )
        return int(cur.lastrowid)


def authenticate(username: str, pin: str) -> int | None:
    username = username.strip().lower()
    with _connect() as con:
        row = con.execute(
            "SELECT id, pin_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    if not row:
        return None
    user_id, pin_hash = row
    ok = bcrypt.checkpw(pin.encode("utf-8"), pin_hash)
    return int(user_id) if ok else None


def get_or_create_user(username: str, pin: str) -> int:
    user_id = authenticate(username, pin)
    if user_id is not None:
        return user_id
    return create_user(username, pin)


def save_scan(
    user_id: int,
    image_path: str | None,
    predicted_class: str,
    confidence: float,
    bin_text: str,
    theme: str,
):
    now = datetime.utcnow().isoformat()
    with _connect() as con:
        con.execute(
            """
            INSERT INTO scans(user_id, created_at, image_path, predicted_class, confidence, bin_text, theme)
            VALUES(?,?,?,?,?,?,?)
            """,
            (user_id, now, image_path, predicted_class, confidence, bin_text, theme),
        )


def list_scans(user_id: int, limit: int = 50):
    with _connect() as con:
        rows = con.execute(
            """
            SELECT created_at, image_path, predicted_class, confidence, bin_text, theme
            FROM scans
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()

    return [
        {
            "created_at": r[0],
            "image_path": r[1],
            "predicted_class": r[2],
            "confidence": float(r[3]),
            "bin_text": r[4],
            "theme": r[5],
        }
        for r in rows
    ]


def clear_scans(user_id: int):
    with _connect() as con:
        con.execute("DELETE FROM scans WHERE user_id = ?", (user_id,))
