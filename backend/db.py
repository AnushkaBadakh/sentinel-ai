"""
db.py — SQLite persistence layer for SentinelAI.

Why SQLite instead of PostgreSQL?
The Modus brief requires the solution to be reproducible without buying or
installing any external service, and to keep working the same way for an
evaluator who just clones the repo and runs it. SQLite is part of the Python
standard library (zero installs, zero network, zero licence), stores data in
a single file (sentinel.db) that survives restarts, and supports everything
the schema below needs (foreign keys, indexes, JSON text columns). The schema
is plain relational SQL, so migrating to PostgreSQL later is a drop-in change
(swap the connection layer, keep the DDL almost verbatim) — that migration
path is documented in docs/architecture.md.
"""

import sqlite3
import os
import json
import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "sentinel.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS teams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    specialisation TEXT,
    capacity INTEGER NOT NULL DEFAULT 100
);

CREATE TABLE IF NOT EXISTS technologies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    category TEXT,
    description TEXT
);

CREATE TABLE IF NOT EXISTS initiatives (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    owner TEXT,
    status TEXT DEFAULT 'Planned',
    priority TEXT DEFAULT 'Medium',
    start_date TEXT,
    end_date TEXT,
    budget INTEGER DEFAULT 0,
    business_criticality INTEGER DEFAULT 3,
    is_synthetic_new INTEGER DEFAULT 0,
    created_at TEXT
);

-- an initiative can depend on another initiative OR on a technology node
CREATE TABLE IF NOT EXISTS dependencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,      -- 'initiative'
    source_id INTEGER NOT NULL,
    target_type TEXT NOT NULL,      -- 'initiative' | 'technology'
    target_id INTEGER NOT NULL,
    dependency_type TEXT NOT NULL,  -- technical|data|process|team|resource|timeline
    criticality INTEGER DEFAULT 3,  -- 1-5
    reason TEXT,
    created_by TEXT DEFAULT 'system',
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS initiative_teams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    initiative_id INTEGER NOT NULL,
    team_id INTEGER NOT NULL,
    allocation INTEGER NOT NULL DEFAULT 20   -- % of team capacity consumed
);

CREATE TABLE IF NOT EXISTS initiative_technologies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    initiative_id INTEGER NOT NULL,
    technology_id INTEGER NOT NULL,
    relationship TEXT DEFAULT 'requires'  -- requires | produces
);

CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    initiative_id INTEGER,
    initiative_name TEXT,
    risk_score INTEGER,
    risk_level TEXT,
    reasoning TEXT,
    payload_json TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_name TEXT DEFAULT 'demo-user',
    action TEXT,
    entity TEXT,
    details TEXT,
    timestamp TEXT
);
"""


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    fresh = not os.path.exists(DB_PATH)
    conn = get_conn()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    if fresh:
        from seed_data import seed_all
        seed_all()


def now():
    return datetime.datetime.utcnow().isoformat()


def log_audit(action, entity, details=""):
    conn = get_conn()
    conn.execute(
        "INSERT INTO audit_logs (user_name, action, entity, details, timestamp) VALUES (?,?,?,?,?)",
        ("demo-user", action, entity, json.dumps(details) if not isinstance(details, str) else details, now()),
    )
    conn.commit()
    conn.close()
