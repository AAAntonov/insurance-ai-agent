import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
SESSION = "X-Session-Token"


def _login(user_id: str) -> str:
    return client.post("/api/auth/login", json={"user_id": user_id}).json()["session_token"]


class TestHealthDetails:
    def test_health_ok(self):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_health_details_no_secrets(self):
        r = client.get("/api/health/details")
        assert r.status_code == 200
        body = json.dumps(r.json())
        assert "sk-" not in body
        assert "openrouter_configured" in r.json()["secrets"]
        assert "app" in r.json()


class TestDocumentsAPI:
    def test_employee_forbidden(self):
        token = _login("emp-001")
        r = client.get("/api/documents", headers={SESSION: token})
        assert r.status_code == 403

    def test_admin_list(self):
        token = _login("admin-001")
        r = client.get("/api/documents", headers={SESSION: token})
        assert r.status_code == 200
        assert isinstance(r.json(), list)


class TestSettingsAPI:
    def test_settings_summary_admin(self):
        token = _login("admin-001")
        r = client.get("/api/settings/summary", headers={SESSION: token})
        assert r.status_code == 200
        data = r.json()
        assert "demo_mode" in data
        assert "sk-" not in json.dumps(data)


class TestAdminBackup:
    def test_create_and_list_backup(self, tmp_path: Path, monkeypatch):
        from app.admin import backup as backup_mod

        monkeypatch.setattr(backup_mod, "BACKUP_ROOT", tmp_path / "backups")
        token = _login("admin-001")
        r = client.post("/api/admin/backup", headers={SESSION: token})
        assert r.status_code == 200
        backup_id = r.json()["backup_id"]
        r2 = client.get("/api/admin/backups", headers={SESSION: token})
        assert r2.status_code == 200
        assert any(b["backup_id"] == backup_id for b in r2.json())

    def test_restore_requires_confirm(self, tmp_path: Path, monkeypatch):
        from app.admin import backup as backup_mod

        monkeypatch.setattr(backup_mod, "BACKUP_ROOT", tmp_path / "backups")
        token = _login("admin-001")
        created = client.post("/api/admin/backup", headers={SESSION: token}).json()
        r = client.post(f"/api/admin/backups/{created['backup_id']}/restore", headers={SESSION: token})
        assert r.status_code == 400


class TestUnifiedErrors:
    def test_validation_error_format(self):
        r = client.post("/api/auth/login", json={})
        assert r.status_code == 422
        data = r.json()
        assert "code" in data
        assert "request_id" in data
        assert "timestamp" in data
