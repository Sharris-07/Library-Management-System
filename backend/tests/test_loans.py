"""Book circulation API tests using lightweight MongoDB collection doubles."""
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from backend.app.extensions import mongo


class Cursor:
    def __init__(self, documents):
        self.documents = list(documents)

    def sort(self, field, direction):
        self.documents.sort(key=lambda item: item.get(field), reverse=direction < 0)
        return self

    def __iter__(self):
        return iter(self.documents)


class Collection:
    def __init__(self):
        self.documents = []

    def _matches(self, document, query):
        for key, expected in query.items():
            if isinstance(expected, dict):
                if "$gt" in expected and not document.get(key, 0) > expected["$gt"]:
                    return False
                if "$in" in expected and document.get(key) not in expected["$in"]:
                    return False
            elif document.get(key) != expected:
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
        self.documents.append(saved)
        return type("InsertResult", (), {"inserted_id": saved["_id"]})()

    def find_one_and_update(self, query, update, return_document=None):
        for doc in self.documents:
            if self._matches(doc, query):
                for key, value in update.get("$set", {}).items():
                    doc[key] = value
                return dict(doc)
        return None

    def update_one(self, query, update):
        for doc in self.documents:
            if self._matches(doc, query):
                for key, value in update.get("$set", {}).items():
                    doc[key] = value
                return type("UpdateResult", (), {"modified_count": 1})()
        return type("UpdateResult", (), {"modified_count": 0})()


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


def register_login(client, database, email, role):
    response = client.post("/api/auth/register", json={
        "full_name": email.split("@")[0],
        "email": email,
        "password": "secure-password",
    })
    assert response.status_code == 201
    user_id = response.get_json()["user"]["id"]
    database["users"].documents[-1]["role"] = role
    response = client.post("/api/auth/login", json={
        "email": email, "password": "secure-password",
    })
    assert response.status_code == 200
    return user_id


def setup_copy(database):
    student_id = ObjectId()
    database["users"].documents.append({
        "_id": student_id, "email": "student@example.com",
        "full_name": "Student", "role": "STUDENT", "is_active": True,
    })
    copy_id = ObjectId()
    database["book_copies"].documents.append({
        "_id": copy_id, "book_id": ObjectId(), "library_id": ObjectId(),
        "accession_number": "ACC-001", "status": "AVAILABLE",
    })
    return str(student_id), str(copy_id)


def test_librarian_can_issue_copy_and_student_sees_loan(client, monkeypatch):
    database = fake_database(monkeypatch)
    student_id = register_login(client, database, "borrower@example.com", "STUDENT")
    client.post("/api/auth/logout")
    copy_id = ObjectId()
    database["book_copies"].documents.append({
        "_id": copy_id, "book_id": ObjectId(), "library_id": ObjectId(),
        "accession_number": "ACC-001", "status": "AVAILABLE",
    })
    register_login(client, database, "librarian@example.com", "LIBRARIAN")

    response = client.post("/api/loans/issue", json={
        "student_id": student_id, "copy_id": str(copy_id),
    })
    assert response.status_code == 201
    loan = response.get_json()["loan"]
    assert loan["status"] == "ACTIVE"
    assert database["book_copies"].documents[0]["status"] == "ON_LOAN"

    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "borrower@example.com", "password": "secure-password",
    })
    history = client.get("/api/my/loans")
    assert history.status_code == 200
    assert history.get_json()["loans"][0]["id"] == loan["id"]


def test_copy_cannot_be_issued_twice(client, monkeypatch):
    database = fake_database(monkeypatch)
    student_id, copy_id = setup_copy(database)
    register_login(client, database, "librarian@example.com", "LIBRARIAN")

    first = client.post("/api/loans/issue", json={
        "student_id": student_id, "copy_id": copy_id,
    })
    second = client.post("/api/loans/issue", json={
        "student_id": student_id, "copy_id": copy_id,
    })
    assert first.status_code == 201
    assert second.status_code == 409
    assert len(database["loans"].documents) == 1


def test_returning_book_restores_copy_availability(client, monkeypatch):
    database = fake_database(monkeypatch)
    student_id, copy_id = setup_copy(database)
    register_login(client, database, "librarian@example.com", "LIBRARIAN")

    issued = client.post("/api/loans/issue", json={
        "student_id": student_id, "copy_id": copy_id,
    }).get_json()["loan"]
    returned = client.post(f"/api/loans/{issued['id']}/return")
    assert returned.status_code == 200
    assert returned.get_json()["loan"]["status"] == "RETURNED"
    assert database["book_copies"].documents[0]["status"] == "AVAILABLE"


def test_student_cannot_issue_or_return_books(client, monkeypatch):
    database = fake_database(monkeypatch)
    student_id = register_login(client, database, "student@example.com", "STUDENT")
    copy_id = ObjectId()
    database["book_copies"].documents.append({
        "_id": copy_id, "book_id": ObjectId(), "library_id": ObjectId(),
        "accession_number": "ACC-STUDENT-001", "status": "AVAILABLE",
    })

    response = client.post("/api/loans/issue", json={
        "student_id": student_id, "copy_id": str(copy_id),
    })
    assert response.status_code == 403
    response = client.get("/api/loans")
    assert response.status_code == 403


def test_issue_rejects_nonexistent_student(client, monkeypatch):
    database = fake_database(monkeypatch)
    _, copy_id = setup_copy(database)
    register_login(client, database, "librarian@example.com", "LIBRARIAN")

    response = client.post("/api/loans/issue", json={
        "student_id": str(ObjectId()), "copy_id": copy_id,
    })
    assert response.status_code == 404
    assert database["book_copies"].documents[0]["status"] == "AVAILABLE"


def test_returning_same_loan_twice_is_rejected(client, monkeypatch):
    database = fake_database(monkeypatch)
    student_id, copy_id = setup_copy(database)
    register_login(client, database, "librarian@example.com", "LIBRARIAN")

    issued = client.post("/api/loans/issue", json={
        "student_id": student_id, "copy_id": copy_id,
    }).get_json()["loan"]
    assert client.post(f"/api/loans/{issued['id']}/return").status_code == 200
    second = client.post(f"/api/loans/{issued['id']}/return")
    assert second.status_code == 409


def create_reservable_book(database):
    book_id = ObjectId()
    database["books"].documents.append({
        "_id": book_id, "title": "Distributed Systems", "authors": ["Author"],
    })
    return book_id


def test_student_can_reserve_book_when_all_copies_are_unavailable(client, monkeypatch):
    database = fake_database(monkeypatch)
    book_id = create_reservable_book(database)
    register_login(client, database, "reserve@example.com", "STUDENT")

    response = client.post(f"/api/books/{book_id}/reservations")
    assert response.status_code == 201
    reservation = response.get_json()["reservation"]
    assert reservation["status"] == "WAITING"
    assert reservation["book_id"] == str(book_id)

    history = client.get("/api/my/reservations")
    assert history.status_code == 200
    assert history.get_json()["reservations"][0]["id"] == reservation["id"]


def test_student_cannot_reserve_when_a_copy_is_available(client, monkeypatch):
    database = fake_database(monkeypatch)
    book_id = create_reservable_book(database)
    register_login(client, database, "available@example.com", "STUDENT")
    database["book_copies"].documents.append({
        "_id": ObjectId(), "book_id": book_id, "status": "AVAILABLE",
    })

    response = client.post(f"/api/books/{book_id}/reservations")
    assert response.status_code == 409
    assert len(database["book_reservations"].documents) == 0


def test_student_cannot_create_duplicate_active_reservation(client, monkeypatch):
    database = fake_database(monkeypatch)
    book_id = create_reservable_book(database)
    register_login(client, database, "duplicate@example.com", "STUDENT")

    first = client.post(f"/api/books/{book_id}/reservations")
    second = client.post(f"/api/books/{book_id}/reservations")
    assert first.status_code == 201
    assert second.status_code == 409
    assert len(database["book_reservations"].documents) == 1


def test_staff_allocates_available_copy_to_oldest_waiting_reservation(client, monkeypatch):
    database = fake_database(monkeypatch)
    book_id = create_reservable_book(database)
    first_user = register_login(client, database, "first@example.com", "STUDENT")
    first = client.post(f"/api/books/{book_id}/reservations").get_json()["reservation"]
    client.post("/api/auth/logout")

    second_user = register_login(client, database, "second@example.com", "STUDENT")
    second = client.post(f"/api/books/{book_id}/reservations").get_json()["reservation"]
    client.post("/api/auth/logout")

    copy_id = ObjectId()
    database["book_copies"].documents.append({
        "_id": copy_id, "book_id": book_id, "status": "AVAILABLE",
    })
    register_login(client, database, "librarian-reservations@example.com", "LIBRARIAN")

    allocated = client.post(f"/api/books/{book_id}/reservations/allocate-next")
    assert allocated.status_code == 200
    reservation = allocated.get_json()["reservation"]
    assert reservation["id"] == first["id"]
    assert reservation["user_id"] == first_user
    assert reservation["status"] == "READY_FOR_PICKUP"
    assert database["book_copies"].documents[0]["status"] == "RESERVED"

    queue = client.get(f"/api/books/{book_id}/reservations")
    assert queue.status_code == 200
    queued = queue.get_json()["reservations"]
    assert [item["id"] for item in queued] == [first["id"], second["id"]]
    assert [item["status"] for item in queued] == ["READY_FOR_PICKUP", "WAITING"]


def test_student_cancelling_ready_reservation_releases_copy(client, monkeypatch):
    database = fake_database(monkeypatch)
    book_id = create_reservable_book(database)
    register_login(client, database, "cancel-ready@example.com", "STUDENT")
    reservation = client.post(f"/api/books/{book_id}/reservations").get_json()["reservation"]

    copy_id = ObjectId()
    database["book_copies"].documents.append({
        "_id": copy_id, "book_id": book_id, "status": "AVAILABLE",
    })
    client.post("/api/auth/logout")
    register_login(client, database, "reservation-staff@example.com", "LIBRARIAN")
    allocated = client.post(f"/api/books/{book_id}/reservations/allocate-next")
    assert allocated.status_code == 200

    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "cancel-ready@example.com", "password": "secure-password",
    })
    cancelled = client.post(f"/api/reservations/{reservation['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.get_json()["reservation"]["status"] == "CANCELLED"
    assert database["book_copies"].documents[0]["status"] == "AVAILABLE"


def create_returned_overdue_loan(database, days_overdue=4):
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    loan_id, user_id = ObjectId(), ObjectId()
    database["loans"].documents.append({
        "_id": loan_id, "copy_id": ObjectId(), "user_id": user_id,
        "issued_by": ObjectId(), "borrowed_at": now - timedelta(days=20),
        "due_at": now - timedelta(days=days_overdue),
        "returned_at": now, "received_by": ObjectId(), "status": "RETURNED",
        "created_at": now - timedelta(days=20), "updated_at": now,
    })
    return str(loan_id), user_id


def test_staff_can_assess_overdue_fine_once(client, monkeypatch):
    database = fake_database(monkeypatch)
    loan_id, _ = create_returned_overdue_loan(database, days_overdue=4)
    register_login(client, database, "fines-librarian@example.com", "LIBRARIAN")

    first = client.post(f"/api/loans/{loan_id}/fine")
    second = client.post(f"/api/loans/{loan_id}/fine")
    assert first.status_code == 201
    assert second.status_code == 201
    fine = first.get_json()["fine"]
    assert fine["assessed_amount_cents"] == 200
    assert fine["currency"] == "EUR"
    assert len(database["fines"].documents) == 1


def test_staff_can_record_partial_and_full_cash_payments(client, monkeypatch):
    database = fake_database(monkeypatch)
    loan_id, _ = create_returned_overdue_loan(database, days_overdue=4)
    register_login(client, database, "fine-assessor@example.com", "LIBRARIAN")
    assessed = client.post(f"/api/loans/{loan_id}/fine")
    assert assessed.status_code == 201
    fine = assessed.get_json()["fine"]
    client.post("/api/auth/logout")
    register_login(client, database, "cashier@example.com", "RECEPTION")

    first = client.post(f"/api/fines/{fine['id']}/payments", json={
        "amount_cents": 100, "idempotency_key": "receipt-part-001",
    })
    assert first.status_code == 201
    assert first.get_json()["payment"]["method"] == "CASH"

    duplicate = client.post(f"/api/fines/{fine['id']}/payments", json={
        "amount_cents": 100, "idempotency_key": "receipt-part-001",
    })
    assert duplicate.status_code == 201
    assert len(database["payments"].documents) == 1

    second = client.post(f"/api/fines/{fine['id']}/payments", json={
        "amount_cents": 100, "idempotency_key": "receipt-part-002",
    })
    assert second.status_code == 201
    assert database["fines"].documents[0]["amount_paid_cents"] == 200
    assert database["fines"].documents[0]["status"] == "PAID"


def test_payment_cannot_exceed_outstanding_fine(client, monkeypatch):
    database = fake_database(monkeypatch)
    loan_id, _ = create_returned_overdue_loan(database, days_overdue=2)
    register_login(client, database, "overpay-cashier@example.com", "LIBRARIAN")
    fine = client.post(f"/api/loans/{loan_id}/fine").get_json()["fine"]

    response = client.post(f"/api/fines/{fine['id']}/payments", json={
        "amount_cents": 101, "idempotency_key": "overpay-001",
    })
    assert response.status_code == 409
    assert len(database["payments"].documents) == 0


def test_student_can_view_own_fines_but_cannot_record_payment(client, monkeypatch):
    database = fake_database(monkeypatch)
    loan_id, student_id = create_returned_overdue_loan(database, days_overdue=1)
    registered_student_id = register_login(client, database, "fine-student@example.com", "STUDENT")
    database["loans"].documents[0]["user_id"] = ObjectId(registered_student_id)
    fine = client.post(f"/api/loans/{loan_id}/fine")
    assert fine.status_code == 403
    client.post("/api/auth/logout")
    register_login(client, database, "fine-librarian@example.com", "LIBRARIAN")
    fine = client.post(f"/api/loans/{loan_id}/fine").get_json()["fine"]
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "fine-student@example.com", "password": "secure-password",
    })
    history = client.get("/api/my/fines")
    assert history.status_code == 200
    assert history.get_json()["fines"][0]["id"] == fine["id"]
    denied = client.post(f"/api/fines/{fine['id']}/payments", json={
        "amount_cents": 50, "idempotency_key": "student-payment",
    })
    assert denied.status_code == 403


def test_librarian_can_waive_outstanding_fine_with_reason(client, monkeypatch):
    database = fake_database(monkeypatch)
    loan_id, _ = create_returned_overdue_loan(database, days_overdue=3)
    register_login(client, database, "waiver-admin@example.com", "ADMIN")
    fine = client.post(f"/api/loans/{loan_id}/fine").get_json()["fine"]

    response = client.post(f"/api/fines/{fine['id']}/waive", json={"reason": "Approved exception"})
    assert response.status_code == 200
    assert response.get_json()["fine"]["status"] == "WAIVED"
    assert response.get_json()["fine"]["outstanding_amount_cents"] == 0


def test_librarian_fulfills_ready_reservation_and_issues_reserved_copy(client, monkeypatch):
    database = fake_database(monkeypatch)
    student_id = ObjectId()
    database["users"].documents.append({
        "_id": student_id, "email": "pickup-student@example.com",
        "full_name": "Pickup Student", "role": "STUDENT", "is_active": True,
    })
    book_id, copy_id, reservation_id = ObjectId(), ObjectId(), ObjectId()
    now = datetime.now(timezone.utc)
    database["books"].documents.append({"_id": book_id, "title": "Operating Systems", "authors": ["Author"]})
    database["book_copies"].documents.append({
        "_id": copy_id, "book_id": book_id, "status": "RESERVED",
    })
    database["book_reservations"].documents.append({
        "_id": reservation_id, "book_id": book_id, "user_id": student_id,
        "copy_id": copy_id, "status": "READY_FOR_PICKUP",
        "requested_at": now, "allocated_at": now,
        "hold_until": now + timedelta(days=2), "created_at": now, "updated_at": now,
    })
    register_login(client, database, "pickup-librarian@example.com", "LIBRARIAN")

    response = client.post(f"/api/reservations/{reservation_id}/fulfill")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["reservation"]["status"] == "FULFILLED"
    assert payload["loan"]["status"] == "ACTIVE"
    assert payload["loan"]["user_id"] == str(student_id)
    assert database["book_copies"].documents[0]["status"] == "ON_LOAN"
    assert len(database["loans"].documents) == 1

def test_student_cannot_exceed_five_active_loans(client, monkeypatch):
    database = fake_database(monkeypatch)
    student_id, copy_id = setup_copy(database)
    student_oid = ObjectId(student_id)
    now = datetime.now(timezone.utc)
    for index in range(5):
        database["loans"].documents.append({
            "_id": ObjectId(), "copy_id": ObjectId(), "user_id": student_oid,
            "issued_by": ObjectId(), "borrowed_at": now, "due_at": now + timedelta(days=14),
            "status": "ACTIVE",
        })
    register_login(client, database, "loan-limit-librarian@example.com", "LIBRARIAN")

    response = client.post("/api/loans/issue", json={"student_id": student_id, "copy_id": copy_id})

    assert response.status_code == 409
    assert "maximum of five active loans" in response.get_json()["error"]
    assert database["book_copies"].documents[0]["status"] == "AVAILABLE"

def test_expired_ready_reservation_releases_copy_when_student_views_history(client, monkeypatch):
    database = fake_database(monkeypatch)
    student_id = ObjectId()
    database["users"].documents.append({
        "_id": student_id, "email": "expired-student@example.com",
        "full_name": "Expired Student", "role": "STUDENT", "is_active": True,
    })
    book_id, copy_id, reservation_id = ObjectId(), ObjectId(), ObjectId()
    now = datetime.now(timezone.utc)
    database["books"].documents.append({"_id": book_id, "title": "Computer Networks", "authors": ["Author"]})
    database["book_copies"].documents.append({"_id": copy_id, "book_id": book_id, "status": "RESERVED"})
    database["book_reservations"].documents.append({
        "_id": reservation_id, "book_id": book_id, "user_id": student_id,
        "copy_id": copy_id, "status": "READY_FOR_PICKUP",
        "requested_at": now - timedelta(days=5), "allocated_at": now - timedelta(days=4),
        "hold_until": now - timedelta(days=1), "created_at": now - timedelta(days=5), "updated_at": now - timedelta(days=4),
    })
    register_login(client, database, "expired-student@example.com", "STUDENT")

    response = client.get("/api/my/reservations")

    assert response.status_code == 200
    assert response.get_json()["reservations"][0]["status"] == "EXPIRED"
    assert database["book_copies"].documents[0]["status"] == "AVAILABLE"

def test_expired_ready_reservation_cannot_be_cancelled_as_active(client, monkeypatch):
    database = fake_database(monkeypatch)
    student_id = ObjectId()
    database["users"].documents.append({
        "_id": student_id, "email": "expired-cancel@example.com",
        "full_name": "Expired Student", "role": "STUDENT", "is_active": True,
    })
    book_id, copy_id, reservation_id = ObjectId(), ObjectId(), ObjectId()
    now = datetime.now(timezone.utc)
    database["books"].documents.append({"_id": book_id, "title": "Database Systems", "authors": ["Author"]})
    database["book_copies"].documents.append({"_id": copy_id, "book_id": book_id, "status": "RESERVED"})
    database["book_reservations"].documents.append({
        "_id": reservation_id, "book_id": book_id, "user_id": student_id,
        "copy_id": copy_id, "status": "READY_FOR_PICKUP",
        "requested_at": now - timedelta(days=5), "allocated_at": now - timedelta(days=4),
        "hold_until": now - timedelta(days=1), "created_at": now - timedelta(days=5), "updated_at": now - timedelta(days=4),
    })
    register_login(client, database, "expired-cancel@example.com", "STUDENT")

    response = client.post(f"/api/reservations/{reservation_id}/cancel")

    assert response.status_code == 409
    assert "already expired" in response.get_json()["error"]
    assert database["book_reservations"].documents[0]["status"] == "EXPIRED"
    assert database["book_copies"].documents[0]["status"] == "AVAILABLE"