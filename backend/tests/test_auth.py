import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth.session import clear_all_sessions
from app.core.config.loader import reset_config_cache
from app.main import app

client = TestClient(app)

SESSION_HEADER = "X-Session-Token"


@pytest.fixture(autouse=True)
def reset_auth_state():
    clear_all_sessions()
    reset_config_cache()
    yield
    clear_all_sessions()
    reset_config_cache()


def _login(user_id: str) -> str:
    response = client.post("/api/auth/login", json={"user_id": user_id})
    assert response.status_code == 200
    return response.json()["session_token"]


def _auth_headers(token: str) -> dict[str, str]:
    return {SESSION_HEADER: token}


class TestAuthLogin:
    def test_login_success_employee(self):
        response = client.post("/api/auth/login", json={"user_id": "emp-001"})
        assert response.status_code == 200
        data = response.json()
        assert "session_token" in data
        assert data["user"]["id"] == "emp-001"
        assert data["user"]["role"] == "employee"

    def test_login_success_methodologist(self):
        response = client.post("/api/auth/login", json={"user_id": "meth-001"})
        assert response.status_code == 200
        assert response.json()["user"]["role"] == "methodologist"

    def test_login_success_admin(self):
        response = client.post("/api/auth/login", json={"user_id": "admin-001"})
        assert response.status_code == 200
        assert response.json()["user"]["role"] == "admin"

    def test_login_inactive_user(self):
        response = client.post("/api/auth/login", json={"user_id": "emp-inactive"})
        assert response.status_code == 403
        assert "неактивен" in response.json()["message"].lower()

    def test_login_unknown_user(self):
        response = client.post("/api/auth/login", json={"user_id": "unknown-user"})
        assert response.status_code == 404
        assert "не найден" in response.json()["message"].lower()


class TestAuthSession:
    def test_get_current_user(self):
        token = _login("emp-001")
        response = client.get("/api/auth/me", headers=_auth_headers(token))
        assert response.status_code == 200
        assert response.json()["email"] == "anna.smirnova@example.com"

    def test_get_me_without_token(self):
        response = client.get("/api/auth/me")
        assert response.status_code == 401

    def test_get_me_invalid_token(self):
        response = client.get("/api/auth/me", headers=_auth_headers("invalid-token"))
        assert response.status_code == 401

    def test_logout(self):
        token = _login("emp-001")
        response = client.post("/api/auth/logout", headers=_auth_headers(token))
        assert response.status_code == 200

        me_response = client.get("/api/auth/me", headers=_auth_headers(token))
        assert me_response.status_code == 401


class TestAuthUsers:
    def test_list_active_users(self):
        response = client.get("/api/auth/users")
        assert response.status_code == 200
        users = response.json()
        ids = {u["id"] for u in users}
        assert "emp-001" in ids
        assert "meth-001" in ids
        assert "meth-002" in ids
        assert "admin-001" in ids
        assert "emp-inactive" not in ids


class TestRoleAccess:
    def test_employee_can_access_chat(self):
        token = _login("emp-001")
        response = client.get("/api/auth/access/chat", headers=_auth_headers(token))
        assert response.status_code == 200

    def test_methodologist_cannot_access_chat(self):
        token = _login("meth-001")
        response = client.get("/api/auth/access/chat", headers=_auth_headers(token))
        assert response.status_code == 403

    def test_methodologist_can_access_tasks(self):
        token = _login("meth-001")
        response = client.get("/api/auth/access/tasks", headers=_auth_headers(token))
        assert response.status_code == 200
        assert response.json()["insurance_types"] == ["osago"]

    def test_employee_cannot_access_tasks(self):
        token = _login("emp-001")
        response = client.get("/api/auth/access/tasks", headers=_auth_headers(token))
        assert response.status_code == 403

    def test_admin_can_access_all_sections(self):
        token = _login("admin-001")
        assert client.get("/api/auth/access/chat", headers=_auth_headers(token)).status_code == 200
        assert client.get("/api/auth/access/tasks", headers=_auth_headers(token)).status_code == 200
        assert client.get("/api/auth/access/admin", headers=_auth_headers(token)).status_code == 200

    def test_employee_cannot_access_admin(self):
        token = _login("emp-001")
        response = client.get("/api/auth/access/admin", headers=_auth_headers(token))
        assert response.status_code == 403

    def test_methodologist_cannot_access_admin(self):
        token = _login("meth-001")
        response = client.get("/api/auth/access/admin", headers=_auth_headers(token))
        assert response.status_code == 403


class TestUsersFile:
    def test_users_json_structure(self, project_root: Path):
        users_path = project_root / "data" / "users.json"
        users = json.loads(users_path.read_text(encoding="utf-8"))
        assert len(users) >= 4
        required_fields = {"id", "name", "email", "role", "insurance_types", "active"}
        for user in users:
            assert required_fields.issubset(user.keys())
