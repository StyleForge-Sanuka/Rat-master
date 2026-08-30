# RATLAB X

RATLAB X is a consent-based Android security research laboratory starter project. It provides a dashboard, a Flask API, a SQLite database, safe allow-listed commands, APK sample analysis metadata, demo devices, and audit logging.

## Run the backend/dashboard

Windows PowerShell:

```powershell
cd ratlab-x\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python server.py
```

Linux/macOS:

```bash
cd ratlab-x/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python server.py
```

Open `http://127.0.0.1:8080`. The backend prints a lab API token; enter it once in the dashboard.

## Android client

The repository contains an Android starter layout under `android-client/`. Create/open the module in Android Studio and point the API base URL at the host-only backend used by your emulator. Keep device pairing explicit.

## Safety boundary

No stealth collection, credential theft, arbitrary shell execution, hidden camera/microphone access, hidden screen capture, persistence, exploit delivery, destructive commands, or malicious APK repackaging is implemented.
