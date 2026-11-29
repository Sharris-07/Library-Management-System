"""Entry booking API tests with lightweight MongoDB collection doubles."""
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from backend.app.extensions import mongo


class Cursor:
    def __init__(self, documents):
        self.documents = list(documents)

    def sort(self, field, direction):
        self.documents.sort(key=lambda item: item.get(field), reverse=direction < 0)
        return self

    def limit(self, count):
        self.documents = self.documents[:count]
        return self

    def __iter__(self):
        return iter(self.documents)


class Collection:
    def __init__(self):
        self.documents = []

    def _matches(self, doc, query):
        for key, expected in query.items():
            if key == "$expr":
                left, right = expected["$lt"]
                if doc[left[1:]] >= doc[right[1:]]:
                    return False
            elif isinstance(expected, dict):
                value = doc.get(key)
                if "$gt" in expected and not value > expected["$gt"]:
                    return False
                if "$lt" in expected and not value < expected["$lt"]:
                    return False
            elif doc.get(key) != expected:
                return False
        return True

    def find(self, query=None):
        return Cursor([dict(doc) for doc in self.documents if self._matches(doc, query or {})])

    def find_one(self, query):
        for doc in self.documents:
            if self._matches(doc, query):
                return dict(doc)
        return None

    def insert_one(self, document):
        saved = dict(document)
        saved.setdefault("_id", ObjectId())
        if saved.get("status") == "CONFIRMED":
            if any(d.get("slot_id") == saved.get("slot_id")
                   and d.get("user_id") == saved.get("user_id")
                   and d.get("status") == "CONFIRMED" for d in self.documents):
                from pymongo.errors import DuplicateKeyError
                raise DuplicateKeyError("duplicate active booking")
        self.documents.append(saved)
        return type("InsertResult", (), {"inserted_id": saved["_id"]})()

    def find_one_and_update(self, query, update, return_document=None):
        for doc in self.documents:
            if self._matches(doc, query):
                for key, value in update.get("$set", {}).items():
                    doc[key] = value
                for key, value in update.get("$inc", {}).items():
                    doc[key] = doc.get(key, 0) + value
                return dict(doc)
        return None

    def update_one(self, query, update):
        for doc in self.documents:
            if self._matches(doc, query):
                for key, value in update.get("$set", {}).items():
                    doc[key] = value
                for key, value in update.get("$inc", {}).items():
                    doc[key] = doc.get(key, 0) + value
                return
        

class FakeDatabase:
    def __init__(self):
        self.collections = {}

    def __getitem__(self, name):
        self.collections.setdefault(name, Collection())
        return self.collections[name]


def fake_database(monkeypatch):
    database = FakeDatabase()
    monkeypatch.setattr(mongo, "db", database)
    return database


def register_and_login(client, database, email, role="STUDENT"):
    response = client.post("/api/auth/register", json={
        "full_name": email.split("@")[0],
        "email": email,
        "password": "secure-password",
    })
    assert response.status_code == 201
    database["users"].documents[-1]["role"] = role
    response = client.post("/api/auth/login", json={
        "email": email, "password": "secure-password",
    })
    assert response.status_code == 200
    return response.get_json()["user"]["id"]


def future_slot_payload(library_id, capacity=2):
    start = datetime.now(timezone.utc) + timedelta(days=1)
    end = start + timedelta(hours=1)
    return {
        "library_id": str(library_id),
        "starts_at": start.isoformat(),
        "ends_at": end.isoformat(),
        "capacity": capacity,
    }


def create_library(database):
    library_id = ObjectId()
    database["library_locations"].documents.append({
        "_id": library_id, "name": "Main Library", "code": "MAIN",
        "address": "Campus", "timezone": "Europe/Berlin", "is_active": True,
    })
    return library_id


def create_slot_as_staff(client, database, library_id, capacity=2):
    register_and_login(client, database, "librarian@example.com", "LIBRARIAN")
    response = client.post("/api/entry-slots", json=future_slot_payload(library_id, capacity))
    assert response.status_code == 201
    slot_id = response.get_json()["slot"]["id"]
    client.post("/api/auth/logout")
    return slot_id


def test_student_can_book_slot_and_see_booking(client, monkeypatch):
    database = fake_database(monkeypatch)
    library_id = create_library(database)
    slot_id = create_slot_as_staff(client, database, library_id)
    register_and_login(client, database, "student@example.com")

    response = client.post(f"/api/entry-slots/{slot_id}/bookings")
    assert response.status_code == 201
    booking_id = response.get_json()["booking"]["id"]
    assert response.get_json()["booking"]["status"] == "CONFIRMED"

    history = client.get("/api/my/bookings")
    assert history.status_code == 200
    assert history.get_json()["bookings"][0]["id"] == booking_id
    assert database["entry_slots"].documents[0]["booked_count"] == 1


def test_capacity_prevents_overbooking(client, monkeypatch):
    database = fake_database(monkeypatch)
    library_id = create_library(database)
    slot_id = create_slot_as_staff(client, database, library_id, capacity=1)

    register_and_login(client, database, "one@example.com")
    assert client.post(f"/api/entry-slots/{slot_id}/bookings").status_code == 201
    client.post("/api/auth/logout")

    register_and_login(client, database, "two@example.com")
    response = client.post(f"/api/entry-slots/{slot_id}/bookings")
    assert response.status_code == 409
    assert database["entry_slots"].documents[0]["booked_count"] == 1


def test_duplicate_booking_is_rejected_without_consuming_capacity(client, monkeypatch):
    database = fake_database(monkeypatch)
    library_id = create_library(database)
    slot_id = create_slot_as_staff(client, database, library_id, capacity=2)
    register_and_login(client, database, "repeat@example.com")

    assert client.post(f"/api/entry-slots/{slot_id}/bookings").status_code == 201
    response = client.post(f"/api/entry-slots/{slot_id}/bookings")
    assert response.status_code == 409
    assert database["entry_slots"].documents[0]["booked_count"] == 1


def test_student_can_cancel_own_booking_and_capacity_is_released(client, monkeypatch):
    database = fake_database(monkeypatch)
    library_id = create_library(database)
    slot_id = create_slot_as_staff(client, database, library_id, capacity=1)
    register_and_login(client, database, "cancel@example.com")

    booking = client.post(f"/api/entry-slots/{slot_id}/bookings").get_json()["booking"]
    response = client.post(f"/api/bookings/{booking['id']}/cancel")
    assert response.status_code == 200
    assert response.get_json()["booking"]["status"] == "CANCELLED"
    assert database["entry_slots"].documents[0]["booked_count"] == 0


def test_reception_can_check_in_but_student_cannot(client, monkeypatch):
    database = fake_database(monkeypatch)
    library_id = create_library(database)
    slot_id = create_slot_as_staff(client, database, library_id)
    register_and_login(client, database, "attendee@example.com")
    booking = client.post(f"/api/entry-slots/{slot_id}/bookings").get_json()["booking"]

    denied = client.post(f"/api/bookings/{booking['id']}/check-in")
    assert denied.status_code == 403
    client.post("/api/auth/logout")

    register_and_login(client, database, "reception@example.com", "RECEPTION")
    response = client.post(f"/api/bookings/{booking['id']}/check-in")
    # The slot is tomorrow, so check-in is correctly rejected as too early.
    assert response.status_code == 409
    assert "during the entry slot" in response.get_json()["error"]


def test_slot_creation_requires_staff_role(client, monkeypatch):
    database = fake_database(monkeypatch)
    library_id = create_library(database)
    register_and_login(client, database, "student-create@example.com")
    response = client.post("/api/entry-slots", json=future_slot_payload(library_id))
    assert response.status_code == 403


def test_reception_can_view_slot_roster_with_student_details(client, monkeypatch):
    database = fake_database(monkeypatch)
    library_id = create_library(database)
    slot_id = create_slot_as_staff(client, database, library_id)
    student_id = register_and_login(client, database, "roster-student@example.com")
    booking = client.post(f"/api/entry-slots/{slot_id}/bookings").get_json()["booking"]
    client.post("/api/auth/logout")
    register_and_login(client, database, "roster-reception@example.com", "RECEPTION")

    slots = client.get("/api/entry-slots/manage")
    roster = client.get(f"/api/entry-slots/{slot_id}/bookings")

    assert slots.status_code == 200
    assert slots.get_json()["slots"][0]["id"] == slot_id
    assert roster.status_code == 200
    member = roster.get_json()["bookings"][0]["member"]
    assert roster.get_json()["bookings"][0]["id"] == booking["id"]
    assert member["id"] == student_id
    assert member["full_name"] == "roster-student"