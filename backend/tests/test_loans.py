"""Book circulation API tests using lightweight MongoDB collection doubles."""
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
        "student_id": student_id, "copy_id": copy_id,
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
