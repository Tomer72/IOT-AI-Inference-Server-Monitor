"""Small SQLite persistence layer for snapshots and notable events."""

import sqlite3
from datetime import datetime, timezone

from common.config import DATABASE_PATH


def utc_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def initialize_database(db_path=DATABASE_PATH):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                gpu_utilization REAL NOT NULL,
                gpu_temperature REAL NOT NULL,
                vram_usage REAL NOT NULL,
                inference_latency REAL NOT NULL,
                overall_status TEXT NOT NULL
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL
            )"""
        )


def save_reading(metrics, overall_status, db_path=DATABASE_PATH):
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """INSERT INTO readings (
                timestamp, gpu_utilization, gpu_temperature,
                vram_usage, inference_latency, overall_status
            ) VALUES (?, ?, ?, ?, ?, ?)""",
            (
                utc_timestamp(),
                metrics["gpu_utilization"],
                metrics["gpu_temperature"],
                metrics["vram_usage"],
                metrics["inference_latency"],
                overall_status,
            ),
        )


def save_event(event_type, message, status, db_path=DATABASE_PATH):
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """INSERT INTO events (timestamp, event_type, message, status)
               VALUES (?, ?, ?, ?)""",
            (utc_timestamp(), event_type, message, status),
        )


def row_count(table_name, db_path=DATABASE_PATH):
    if table_name not in {"readings", "events"}:
        raise ValueError("unknown table")
    with sqlite3.connect(db_path) as connection:
        return connection.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
