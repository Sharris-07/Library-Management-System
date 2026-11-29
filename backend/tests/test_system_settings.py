"""Tests for administrator-managed borrowing policy settings."""
from datetime import datetime, timezone

from bson import ObjectId
from werkzeug.security import generate_password_hash

from backend.app.extensions import mongo


class Collection:
    def __init__(self):
        self.documents = []

    def find_one(self, query):
        for row in self.documents:
            if all(row.get(key) == value for key, value in query.items()):
                return dict(row)
        return None

    def insert_one(self, document):
        saved = dict(document)
        saved.setdefault("_id", ObjectId())
        self.documents.append(saved)
        return type("InsertResult", (), {"inserted_id": saved["_id"]})()

    def update_one(self, query, update, upsert=False):
        row = next((item for item in self.documents if all(item.get(k) == v for k, v in query.items())), None)
        if row is None and upsert:
            row = dict(query)
            self.documents.append(row)
        if row is None:
            return
        row.update(update.get("$set", {}))
        for key, amount in update.get("$inc", {}).items():
            row[key] = row.get(key, 0) + amount


class FakeDatabase:
    def __init__(self):
        self.collections = {name: Collection() for name in ("users", "system_settings", "activity_logs")}

    def __getitem__(self, name):
        return self.collections.setdefault(name, Collection())


def setup(client, monkeypatch, role="ADMIN"):
    database = FakeDatabase()
    monkeypatch.setattr(mongo, "db", database)
    now = datetime.now(timezone.utc)
    email = "policy-admin@example.com" if role == "ADMIN" else "policy-student@example.com"
    database["users"].documents.append({
        "_id": ObjectId(),
        "email": email,
        "password_hash": generate_password_hash("secure-policy-password"),
        "full_name": "Policy User",
        "role": role,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    })
    response = client.post("/api/auth/login", json={"email": email, "password": "secure-policy-password"})
    assert response.status_code == 200
    return database


def test_admin_can_read_default_policy_settings(client, monkeypatch):
    setup(client, monkeypatch)

    response = client.get("/api/system-settings")

    assert response.status_code == 200
    assert response.get_json()["settings"] == {
        "loan_period_days": 14,
        "fine_daily_rate_cents": 50,
    }


def test_admin_can_save_policy_settings_and_changes_are_persisted(client, monkeypatch):
    database = setup(client, monkeypatch)

    response = client.put("/api/system-settings", json={
        "loan_period_days": 21,
        "fine_daily_rate_cents": 75,
    })

    assert response.status_code == 200
    assert response.get_json()["settings"] == {
        "loan_period_days": 21,
        "fine_daily_rate_cents": 75,
    }
    assert database["system_settings"].find_one({"key": "loan_period_days"})["version"] == 1
    assert database["system_settings"].find_one({"key": "fine_daily_rate_cents"})["value"] == 75


def test_non_admin_cannot_read_or_change_policy_settings(client, monkeypatch):
    setup(client, monkeypatch, "STUDENT")

    assert client.get("/api/system-settings").status_code == 403
    assert client.put("/api/system-settings", json={
        "loan_period_days": 30,
        "fine_daily_rate_cents": 100,
    }).status_code == 403


def test_policy_settings_reject_out_of_range_values(client, monkeypatch):
    setup(client, monkeypatch)

    response = client.put("/api/system-settings", json={
        "loan_period_days": 120,
        "fine_daily_rate_cents": -1,
    })

    assert response.status_code == 400
