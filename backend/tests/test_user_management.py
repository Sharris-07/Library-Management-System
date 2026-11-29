"""Tests for administrator-only staff account provisioning."""
from datetime import datetime, timezone

from bson import ObjectId
from werkzeug.security import generate_password_hash

from backend.app.extensions import mongo


class FakeUsersCollection:
    def __init__(self):
        self.documents = []

    def find_one(self, query):
        for row in self.documents:
            if all(row.get(key) == value for key, value in query.items()):
                return dict(row)
        return None

    def find(self, query):
        rows = [dict(row) for row in self.documents if all(row.get(key) == value for key, value in query.items())]
        return FakeCursor(rows)

    def insert_one(self, document):
        if self.find_one({"email": document["email"]}):
            from pymongo.errors import DuplicateKeyError
            raise DuplicateKeyError("duplicate email")
        saved = dict(document)
        self.documents.append(saved)
        return type("InsertResult", (), {"inserted_id": saved["_id"]})()

    def find_one_and_update(self, query, update, return_document=True):
        for row in self.documents:
            if all(row.get(key) == value for key, value in query.items()):
                row.update(update["$set"])
                return dict(row)
        return None

    def count_documents(self, query):
        return sum(1 for row in self.documents if all(row.get(key) == value for key, value in query.items()))


class FakeCursor(list):
    def sort(self, key, direction):
        return FakeCursor(sorted(self, key=lambda row: row.get(key) or "", reverse=direction == -1))


class FakeLogsCollection:
    def insert_one(self, document):
        return type("InsertResult", (), {"inserted_id": ObjectId()})()


class FakeDatabase:
    def __init__(self):
        self.users = FakeUsersCollection()
        self.activity_logs = FakeLogsCollection()

    def __getitem__(self, name):
        if name == "users":
            return self.users
        if name == "activity_logs":
            return self.activity_logs
        raise KeyError(name)


def install_database(monkeypatch):
    database = FakeDatabase()
    monkeypatch.setattr(mongo, "db", database)
    return database


def add_account(database, role, email):
    now = datetime.now(timezone.utc)
    row = {
        "_id": ObjectId(),
        "email": email,
        "password_hash": generate_password_hash("secure-pass-123"),
        "full_name": role.title() + " User",
        "role": role,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    database.users.documents.append(row)
    return row


def login(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": "secure-pass-123"})
    assert response.status_code == 200


def test_admin_can_create_librarian_account(client, monkeypatch):
    database = install_database(monkeypatch)
    add_account(database, "ADMIN", "admin@example.com")
    login(client, "admin@example.com")

    response = client.post("/api/users/staff", json={
        "full_name": "Library Staff",
        "email": "librarian@example.com",
        "password": "new-password-123",
        "role": "LIBRARIAN",
    })

    assert response.status_code == 201
    user = response.get_json()["user"]
    assert user["role"] == "LIBRARIAN"
    assert user["is_active"] is True
    assert "password_hash" not in user
    stored = database.users.find_one({"email": "librarian@example.com"})
    assert stored["password_hash"] != "new-password-123"


def test_staff_password_must_be_at_least_twelve_characters(client, monkeypatch):
    database = install_database(monkeypatch)
    add_account(database, "ADMIN", "admin@example.com")
    login(client, "admin@example.com")

    response = client.post("/api/users/staff", json={
        "full_name": "Short Password",
        "email": "short@example.com",
        "password": "short123",
        "role": "RECEPTION",
    })

    assert response.status_code == 400
    assert "12 characters" in response.get_json()["error"]

def test_student_cannot_list_or_create_staff(client, monkeypatch):
    database = install_database(monkeypatch)
    add_account(database, "STUDENT", "student@example.com")
    login(client, "student@example.com")

    assert client.get("/api/users").status_code == 403
    assert client.get("/api/members").status_code == 403
    assert client.post("/api/users/staff", json={}).status_code == 403


def test_admin_can_list_users_and_deactivate_staff(client, monkeypatch):
    database = install_database(monkeypatch)
    admin = add_account(database, "ADMIN", "admin@example.com")
    staff = add_account(database, "LIBRARIAN", "librarian@example.com")
    login(client, "admin@example.com")

    listing = client.get("/api/users")
    assert listing.status_code == 200
    assert listing.get_json()["count"] == 2

    response = client.patch(f"/api/users/{staff['_id']}/status", json={"is_active": False})
    assert response.status_code == 200
    assert response.get_json()["user"]["is_active"] is False


def test_admin_cannot_deactivate_own_account(client, monkeypatch):
    database = install_database(monkeypatch)
    admin = add_account(database, "ADMIN", "admin@example.com")
    login(client, "admin@example.com")

    response = client.patch(f"/api/users/{admin['_id']}/status", json={"is_active": False})
    assert response.status_code == 400
    assert "cannot deactivate your own administrator account" in response.get_json()["error"]



def test_librarian_can_search_active_students_without_sensitive_fields(client, monkeypatch):
    database = install_database(monkeypatch)
    add_account(database, "LIBRARIAN", "librarian@example.com")
    student = add_account(database, "STUDENT", "student@example.com")
    login(client, "librarian@example.com")

    response = client.get("/api/members?q=student")

    assert response.status_code == 200
    result = response.get_json()
    assert result["count"] == 1
    assert result["members"][0]["id"] == str(student["_id"])
    assert result["members"][0]["full_name"] == "Student User"
    assert "password_hash" not in result["members"][0]
