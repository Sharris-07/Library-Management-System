"""Audit trail API tests."""
from bson import ObjectId

from backend.app.extensions import mongo
from backend.tests.test_loans import FakeDatabase


def test_successful_registration_and_login_are_audited_without_credentials(client, monkeypatch):
    database = FakeDatabase()
    monkeypatch.setattr(mongo, "db", database)

    registered = client.post("/api/auth/register", json={
        "full_name": "Audit Student",
        "email": "audit-student@example.com",
        "password": "do-not-store-this-password",
    })
    assert registered.status_code == 201
    failed_login = client.post("/api/auth/login", json={
        "email": "audit-student@example.com",
        "password": "incorrect-password",
    })
    assert failed_login.status_code == 401
    login = client.post("/api/auth/login", json={
        "email": "audit-student@example.com",
        "password": "do-not-store-this-password",
    })
    assert login.status_code == 200

    events = database["activity_logs"].documents
    assert [event["action"] for event in events] == [
        "USER_REGISTERED", "USER_LOGIN_FAILED", "USER_LOGGED_IN",
    ]
    # Failed login attempts have no authenticated actor; do not identify
    # an unauthenticated caller by copying their email into the audit record.
    assert events[0]["actor_user_id"] is not None
    assert events[1]["actor_user_id"] is None
    assert events[2]["actor_user_id"] is not None
    assert all("password" not in str(event).lower() for event in events)
    assert all("password_hash" not in str(event).lower() for event in events)


def test_audit_log_search_is_restricted_to_librarian_and_admin(client, monkeypatch):
    database = FakeDatabase()
    monkeypatch.setattr(mongo, "db", database)
    database["activity_logs"].documents.append({
        "_id": ObjectId(), "actor_user_id": ObjectId(), "action": "BOOK_CREATED",
        "entity_type": "BOOK", "entity_id": ObjectId(),
        "occurred_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        "details": {"http_method": "POST"},
    })

    student = client.post("/api/auth/register", json={
        "full_name": "Audit Reader", "email": "audit-reader@example.com",
        "password": "secure-password",
    })
    assert student.status_code == 201
    assert client.get("/api/audit-logs").status_code == 401
    client.post("/api/auth/login", json={
        "email": "audit-reader@example.com", "password": "secure-password",
    })
    assert client.get("/api/audit-logs").status_code == 403
    client.post("/api/auth/logout")

    staff = client.post("/api/auth/register", json={
        "full_name": "Audit Librarian", "email": "audit-librarian@example.com",
        "password": "secure-password",
    })
    assert staff.status_code == 201
    database["users"].documents[-1]["role"] = "LIBRARIAN"
    client.post("/api/auth/login", json={
        "email": "audit-librarian@example.com", "password": "secure-password",
    })
    response = client.get("/api/audit-logs?action=BOOK_CREATED")
    assert response.status_code == 200
    assert response.get_json()["count"] == 1
    assert response.get_json()["logs"][0]["entity_type"] == "BOOK"


def test_audit_log_limit_is_validated(client, monkeypatch):
    database = FakeDatabase()
    monkeypatch.setattr(mongo, "db", database)
    client.post("/api/auth/register", json={
        "full_name": "Limit Librarian", "email": "limit-librarian@example.com",
        "password": "secure-password",
    })
    database["users"].documents[-1]["role"] = "LIBRARIAN"
    client.post("/api/auth/login", json={
        "email": "limit-librarian@example.com", "password": "secure-password",
    })
    assert client.get("/api/audit-logs?limit=500").status_code == 400
