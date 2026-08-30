CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    manufacturer TEXT,
    model TEXT,
    android_version TEXT,
    sdk INTEGER,
    battery INTEGER,
    storage_gb REAL,
    ram_gb REAL,
    network TEXT,
    status TEXT NOT NULL DEFAULT 'offline',
    last_heartbeat TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS apk_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sample_id TEXT UNIQUE NOT NULL,
    filename TEXT NOT NULL,
    package_name TEXT,
    version TEXT,
    sha256 TEXT,
    risk_score INTEGER,
    risk_level TEXT,
    analysis_status TEXT NOT NULL DEFAULT 'queued',
    tags TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'INFO',
    device_id TEXT,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commands (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    command_type TEXT NOT NULL,
    status TEXT NOT NULL,
    result TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT,
    result TEXT NOT NULL,
    created_at TEXT NOT NULL
);
