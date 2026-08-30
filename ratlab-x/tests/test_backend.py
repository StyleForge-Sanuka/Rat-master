import os
import tempfile
import importlib.util
from pathlib import Path


def load_server():
    path = Path(__file__).resolve().parents[1] / 'backend' / 'server.py'
    spec = importlib.util.spec_from_file_location('ratlab_server', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_allowed_commands_are_safe_allowlist():
    mod = load_server()
    assert 'PING' in mod.ALLOWED_COMMANDS
    assert 'GET_DEVICE_INFO' in mod.ALLOWED_COMMANDS
    assert 'EXECUTE_SHELL' not in mod.ALLOWED_COMMANDS


def test_health_endpoint():
    mod = load_server()
    with tempfile.TemporaryDirectory() as td:
        mod.DB_PATH = Path(td) / 'test.db'
        mod.init_db()
        client = mod.app.test_client()
        resp = client.get('/api/health')
        assert resp.status_code == 200
        assert resp.get_json()['mode'] == 'authorized-lab'
