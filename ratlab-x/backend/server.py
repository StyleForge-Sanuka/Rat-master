from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "ratlab.db"
DASHBOARD_DIR = BASE_DIR / "dashboard"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

API_TOKEN = os.environ.get("RATLAB_API_TOKEN") or secrets.token_urlsafe(32)
ALLOWED_COMMANDS = {
    "PING",
    "GET_DEVICE_INFO",
    "GET_BATTERY",
    "GET_STORAGE",
    "GET_NETWORK_STATUS",
    "GET_APP_VERSION",
    "REQUEST_USER_APPROVAL",
    "START_TEST_ACTIVITY",
    "STOP_TEST_ACTIVITY",
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db()
    conn.executescript(
        """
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
        """
    )
    conn.commit()
    conn.close()


def seed_demo():
    conn = db()
    count = conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
    if count == 0:
        demos = [
            ("LAB-0001", "Pixel 7 Lab", "Google", "Pixel 7", "15", 35, 82, 74, 5.2, "Wi-Fi", "online"),
            ("LAB-0002", "Galaxy S24 Lab", "Samsung", "Galaxy S24", "15", 35, 61, 91, 7.1, "Wi-Fi", "online"),
            ("LAB-0003", "Pixel Emulator", "Google", "Android Emulator", "14", 34, 47, 32, 4.0, "Ethernet", "offline"),
        ]
        for row in demos:
            conn.execute(
                """INSERT INTO devices
                (device_id,name,manufacturer,model,android_version,sdk,battery,storage_gb,ram_gb,network,status,last_heartbeat,created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (*row, now(), now()),
            )
        conn.execute(
            "INSERT INTO events(event_type,severity,device_id,message,created_at) VALUES (?,?,?,?,?)",
            ("SYSTEM_READY", "INFO", None, "Demo laboratory initialized", now()),
        )
    conn.commit()
    conn.close()


def authorized() -> bool:
    return request.headers.get("X-Lab-Token") == API_TOKEN


def auth_required():
    if not authorized():
        return jsonify({"error": "unauthorized"}), 401
    return None


def audit(actor: str, action: str, target: str | None, result: str):
    conn = db()
    conn.execute(
        "INSERT INTO audit_logs(actor,action,target,result,created_at) VALUES (?,?,?,?,?)",
        (actor, action, target, result, now()),
    )
    conn.commit()
    conn.close()


@app.get("/api/health")
def health():
    return jsonify({"name": "RATLAB X", "status": "operational", "mode": "authorized-lab"})


@app.get("/api/devices")
def devices():
    denied = auth_required()
    if denied:
        return denied
    conn = db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM devices ORDER BY id DESC")]
    conn.close()
    return jsonify({"devices": rows})


@app.get("/api/devices/<device_id>")
def device(device_id: str):
    denied = auth_required()
    if denied:
        return denied
    conn = db()
    row = conn.execute("SELECT * FROM devices WHERE device_id=?", (device_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "device_not_found"}), 404
    return jsonify(dict(row))


@app.post("/api/devices/pair")
def pair_device():
    denied = auth_required()
    if denied:
        return denied
    payload = request.get_json(silent=True) or {}
    required = ["device_id", "name", "manufacturer", "model", "android_version", "sdk"]
    missing = [x for x in required if x not in payload]
    if missing:
        return jsonify({"error": "missing_fields", "fields": missing}), 400
    conn = db()
    try:
        conn.execute(
            """INSERT INTO devices(device_id,name,manufacturer,model,android_version,sdk,battery,storage_gb,ram_gb,network,status,last_heartbeat,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                payload["device_id"], payload["name"], payload["manufacturer"], payload["model"],
                payload["android_version"], int(payload["sdk"]), payload.get("battery"), payload.get("storage_gb"),
                payload.get("ram_gb"), payload.get("network"), "online", now(), now(),
            ),
        )
        conn.execute(
            "INSERT INTO events(event_type,severity,device_id,message,created_at) VALUES (?,?,?,?,?)",
            ("DEVICE_CONNECTED", "INFO", payload["device_id"], "Lab device paired", now()),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "device_exists"}), 409
    conn.close()
    audit("researcher", "PAIR_DEVICE", payload["device_id"], "SUCCESS")
    return jsonify({"status": "paired", "device_id": payload["device_id"]}), 201


@app.post("/api/devices/<device_id>/heartbeat")
def heartbeat(device_id: str):
    denied = auth_required()
    if denied:
        return denied
    payload = request.get_json(silent=True) or {}
    conn = db()
    cur = conn.execute(
        """UPDATE devices SET battery=COALESCE(?,battery), storage_gb=COALESCE(?,storage_gb), ram_gb=COALESCE(?,ram_gb),
        network=COALESCE(?,network), status='online', last_heartbeat=? WHERE device_id=?""",
        (payload.get("battery"), payload.get("storage_gb"), payload.get("ram_gb"), payload.get("network"), now(), device_id),
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return jsonify({"error": "device_not_found"}), 404
    return jsonify({"status": "ok"})


@app.post("/api/devices/<device_id>/commands")
def command(device_id: str):
    denied = auth_required()
    if denied:
        return denied
    payload = request.get_json(silent=True) or {}
    command_type = payload.get("type")
    if command_type not in ALLOWED_COMMANDS:
        audit("researcher", "COMMAND_REJECTED", device_id, "COMMAND_NOT_ALLOWED")
        return jsonify({"error": "command_not_allowed", "allowed": sorted(ALLOWED_COMMANDS)}), 403
    conn = db()
    exists = conn.execute("SELECT 1 FROM devices WHERE device_id=?", (device_id,)).fetchone()
    if not exists:
        conn.close()
        return jsonify({"error": "device_not_found"}), 404
    created = now()
    conn.execute(
        "INSERT INTO commands(device_id,command_type,status,result,created_at) VALUES (?,?,?,?,?)",
        (device_id, command_type, "queued", None, created),
    )
    conn.execute(
        "INSERT INTO events(event_type,severity,device_id,message,created_at) VALUES (?,?,?,?,?)",
        ("COMMAND_REQUESTED", "INFO", device_id, command_type, created),
    )
    conn.commit()
    conn.close()
    audit("researcher", command_type, device_id, "QUEUED")
    return jsonify({"status": "queued", "command": command_type})


@app.get("/api/events")
def get_events():
    denied = auth_required()
    if denied:
        return denied
    conn = db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT 100")]
    conn.close()
    return jsonify({"events": rows})


@app.get("/api/commands")
def get_commands():
    denied = auth_required()
    if denied:
        return denied
    conn = db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM commands ORDER BY id DESC LIMIT 100")]
    conn.close()
    return jsonify({"commands": rows})


@app.get("/api/audit")
def get_audit():
    denied = auth_required()
    if denied:
        return denied
    conn = db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 100")]
    conn.close()
    return jsonify({"events": rows})


@app.post("/api/samples/analyze")
def analyze_sample():
    denied = auth_required()
    if denied:
        return denied
    if "file" not in request.files:
        return jsonify({"error": "apk_file_required"}), 400
    uploaded = request.files["file"]
    data = uploaded.read()
    if not data:
        return jsonify({"error": "empty_file"}), 400
    sha256 = hashlib.sha256(data).hexdigest()
    sample_id = "SAMPLE-" + sha256[:8].upper()
    filename = uploaded.filename or "sample.apk"
    size = len(data)
    score = min(100, 20 + (size % 60))
    level = "HIGH" if score >= 70 else "MEDIUM" if score >= 40 else "LOW"
    conn = db()
    conn.execute(
        """INSERT OR REPLACE INTO apk_samples(sample_id,filename,package_name,version,sha256,risk_score,risk_level,analysis_status,tags,created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (sample_id, filename, "unknown.package", "unknown", sha256, score, level, "ANALYZED", "uploaded,demo-analysis", now()),
    )
    conn.execute(
        "INSERT INTO events(event_type,severity,device_id,message,created_at) VALUES (?,?,?,?,?)",
        ("APK_ANALYSIS_COMPLETED", level, None, f"{filename} analyzed", now()),
    )
    conn.commit()
    conn.close()
    audit("researcher", "APK_ANALYZE", sample_id, "SUCCESS")
    return jsonify({"sample_id": sample_id, "filename": filename, "sha256": sha256, "size": size, "risk_score": score, "risk_level": level})


@app.get("/api/samples")
def samples():
    denied = auth_required()
    if denied:
        return denied
    conn = db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM apk_samples ORDER BY id DESC")]
    conn.close()
    return jsonify({"samples": rows})


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def dashboard(path: str):
    file_path = DASHBOARD_DIR / path
    if path and file_path.is_file():
        return send_from_directory(DASHBOARD_DIR, path)
    return send_from_directory(DASHBOARD_DIR, "index.html")


if __name__ == "__main__":
    init_db()
    seed_demo()
    print(f"RATLAB X API token: {API_TOKEN}")
    print("Dashboard: http://127.0.0.1:8080")
    app.run(host="127.0.0.1", port=8080, debug=False)
