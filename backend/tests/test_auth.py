"""Tests for registration, login, sessions, and role protection."""
from bson import ObjectId
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash

from backend.app.extensions import mongo
from backend.app.utils.auth import roles_required


class FakeUsersCollection:
    def __init__(self):
        self.documents = []

    def find_one(self, query):
        for document in self.documents:
            if all(document.get(key) == value for key, value in query.items()):
                return dict(document)
        return None

    def insert_one(self, document):
        if self.find_one({"email": document["email"]}):
            raise DuplicateKeyError("duplicate email")
        saved = dict(document)
        self.documents.append(saved)
        class Result:
            inserted_id = saved["_id"]
        return Result()


class FakeDatabase:
    def __init__(self):
        self.users = FakeUsersCollection()

    def __getitem__(self, name):
        if name != "users":
            raise KeyError(name)
        return self.users


def install_fake_database(monkeypatch):
    database = FakeDatabase()
    monkeypatch.setattr(mongo, "db", database)
    return database


def test_student_can_register_and_password_is_hashed(client, monkeypatch):
    database = install_fake_database(monkeypatch)

    response = client.post("/api/auth/register", json={
        "full_name": "Test Student",
        "email": "STUDENT@example.com",
        "password": "secure-pass-123",
        "role": "ADMIN",
    })

    assert response.status_code == 201
    body = response.get_json()
    assert body["user"]["role"] == "STUDENT"
    assert body["user"]["email"] == "student@example.com"
    assert "password_hash" not in body["user"]
    stored = database.users.documents[0]
    assert stored["password_hash"] != "secure-pass-123"
    assert check_password_hash(stored["password_hash"], "secure-pass-123")


def test_registration_rejects_short_password(client, monkeypatch):
    install_fake_database(monkeypatch)
    response = client.post("/api/auth/register", json={
        "full_name": "Test Student",
        "email": "student@example.com",
        "password": "short",
    })
    assert response.status_code == 400


def test_registration_rejects_duplicate_email(client, monkeypatch):
    install_fake_database(monkeypatch)
    payload = {
        "full_name": "Test Student",
        "email": "student@example.com",
        "password": "secure-pass-123",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 201
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 400
    assert "already exists" in response.get_json()["error"]


def test_login_and_current_user_session(client, monkeypatch):
    install_fake_database(monkeypatch)
    client.post("/api/auth/register", json={
        "full_name": "Test Student",
        "email": "student@example.com",
        "password": "secure-pass-123",
    })

    login_response = client.post("/api/auth/login", json={
        "email": "STUDENT@example.com",
        "password": "secure-pass-123",
    })
    assert login_response.status_code == 200
    assert login_response.get_json()["user"]["role"] == "STUDENT"

    me_response = client.get("/api/auth/me")
    assert me_response.status_code == 200
    assert me_response.get_json()["user"]["email"] == "student@example.com"


def test_login_rejects_wrong_password(client, monkeypatch):
    install_fake_database(monkeypatch)
    client.post("/api/auth/register", json={
        "full_name": "Test Student",
        "email": "student@example.com",
        "password": "secure-pass-123",
    })
    response = client.post("/api/auth/login", json={
        "email": "student@example.com",
        "password": "wrong-password",
    })
    assert response.status_code == 401


def test_inactive_user_cannot_login(client, monkeypatch):
    database = install_fake_database(monkeypatch)
    client.post("/api/auth/register", json={
        "full_name": "Test Student",
        "email": "student@example.com",
        "password": "secure-pass-123",
    })
    database.users.documents[0]["is_active"] = False
    response = client.post("/api/auth/login", json={
        "email": "student@example.com",
        "password": "secure-pass-123",
    })
    assert response.status_code == 401


def test_logout_clears_session(client, monkeypatch):
    install_fake_database(monkeypatch)
    client.post("/api/auth/register", json={
        "full_name": "Test Student",
        "email": "student@example.com",
        "password": "secure-pass-123",
    })
    client.post("/api/auth/login", json={
        "email": "student@example.com",
        "password": "secure-pass-123",
    })
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_role_protection_rejects_student_for_admin_route(app, client, monkeypatch):
    install_fake_database(monkeypatch)
    client.post("/api/auth/register", json={
        "full_name": "Test Student",
        "email": "student@example.com",
        "password": "secure-pass-123",
    })
    client.post("/api/auth/login", json={
        "email": "student@example.com",
        "password": "secure-pass-123",
    })

    @app.get("/api/test-admin-only")
    @roles_required("ADMIN")
    def admin_only():
        from flask import jsonify
        return jsonify({"ok": True})

    response = client.get("/api/test-admin-only")
    assert response.status_code == 403
