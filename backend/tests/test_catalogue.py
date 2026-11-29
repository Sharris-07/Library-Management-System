"""Catalogue API tests using in-memory MongoDB collection doubles."""
import re
from bson import ObjectId

from backend.app.extensions import mongo


class Cursor:
    def __init__(self, documents):
        self.documents = list(documents)

    def sort(self, field, direction):
        self.documents.sort(key=lambda item: item.get(field, ""), reverse=direction < 0)
        return self

    def skip(self, amount):
        self.documents = self.documents[amount:]
        return self

    def limit(self, amount):
        self.documents = self.documents[:amount]
        return self

    def __iter__(self):
        return iter(self.documents)


class Collection:
    def __init__(self):
        self.documents = []

    def _matches(self, document, query):
        for key, expected in query.items():
            if key == "$or":
                if not any(self._matches(document, option) for option in expected):
                    return False
            elif isinstance(expected, dict) and "$regex" in expected:
                pattern = expected["$regex"]
                flags = re.IGNORECASE if expected.get("$options") == "i" else 0
                value = document.get(key, "")
                values = value if isinstance(value, list) else [value]
                if not any(re.search(pattern, str(item), flags) for item in values):
                    return False
            elif isinstance(expected, dict) and "$options" in expected:
                continue
            elif isinstance(expected, dict) and "$regex" in expected:
                if not re.search(expected["$regex"], str(document.get(key, "")), re.I):
                    return False
            elif document.get(key) != expected:
                return False
        return True

    def find(self, query=None):
        query = query or {}
        return Cursor([dict(doc) for doc in self.documents if self._matches(doc, query)])

    def find_one(self, query):
        for document in self.documents:
            if self._matches(document, query):
                return dict(document)
        return None

    def update_one(self, query, update):
        for document in self.documents:
            if self._matches(document, query):
                document.update(update.get("$set", {}))
                for field in update.get("$unset", {}):
                    document.pop(field, None)
                break

    def insert_one(self, document):
        saved = dict(document)
        if "_id" not in saved:
            saved["_id"] = ObjectId()
        self.documents.append(saved)
        return type("InsertResult", (), {"inserted_id": saved["_id"]})()


class FakeDatabase:
    def __init__(self):
        self.collections = {}

    def __getitem__(self, name):
        if name not in self.collections:
            self.collections[name] = Collection()
        return self.collections[name]


def fake_database(monkeypatch):
    database = FakeDatabase()
    monkeypatch.setattr(mongo, "db", database)
    return database


def login_as_librarian(client, database):
    response = client.post("/api/auth/register", json={
        "full_name": "Library Staff",
        "email": "staff@example.com",
        "password": "secure-password",
    })
    assert response.status_code == 201
    database["users"].documents[0]["role"] = "LIBRARIAN"
    response = client.post("/api/auth/login", json={
        "email": "staff@example.com",
        "password": "secure-password",
    })
    assert response.status_code == 200


def test_catalogue_is_public_and_returns_empty_list(client, monkeypatch):
    fake_database(monkeypatch)
    response = client.get("/api/books")
    assert response.status_code == 200
    assert response.get_json()["books"] == []


def test_librarian_can_create_book_and_public_can_view_it(client, monkeypatch):
    database = fake_database(monkeypatch)
    login_as_librarian(client, database)
    response = client.post("/api/books", json={
        "title": "Clean Code",
        "authors": ["Robert C. Martin"],
        "isbn": "9780132350884",
        "category": "Software Engineering",
        "publication_year": 2008,
    })
    assert response.status_code == 201
    book_id = response.get_json()["book"]["id"]

    detail = client.get(f"/api/books/{book_id}")
    assert detail.status_code == 200
    assert detail.get_json()["book"]["title"] == "Clean Code"
    assert detail.get_json()["book"]["availability"]["total_copies"] == 0


def test_student_cannot_create_book(client, monkeypatch):
    database = fake_database(monkeypatch)
    client.post("/api/auth/register", json={
        "full_name": "Regular Student",
        "email": "student@example.com",
        "password": "secure-password",
    })
    client.post("/api/auth/login", json={
        "email": "student@example.com",
        "password": "secure-password",
    })
    response = client.post("/api/books", json={
        "title": "Forbidden Book",
        "authors": ["Someone"],
    })
    assert response.status_code == 403


def test_book_creation_validates_required_fields(client, monkeypatch):
    database = fake_database(monkeypatch)
    login_as_librarian(client, database)
    response = client.post("/api/books", json={"title": "No Author"})
    assert response.status_code == 400


def test_catalogue_search_matches_title(client, monkeypatch):
    database = fake_database(monkeypatch)
    login_as_librarian(client, database)
    client.post("/api/books", json={
        "title": "Database Systems",
        "authors": ["Raghu Ramakrishnan"],
    })
    response = client.get("/api/books?q=database")
    assert response.status_code == 200
    assert len(response.get_json()["books"]) == 1


def test_librarian_can_update_catalogue_metadata(client, monkeypatch):
    database = fake_database(monkeypatch)
    login_as_librarian(client, database)
    created = client.post("/api/books", json={"title": "Old Title", "authors": ["Old Author"], "publisher": "Old Publisher"})
    book_id = created.get_json()["book"]["id"]

    response = client.patch(f"/api/books/{book_id}", json={
        "title": "Updated Title", "authors": ["New Author"], "publisher": "", "category": "Databases",
    })

    assert response.status_code == 200
    assert response.get_json()["book"]["title"] == "Updated Title"
    stored = database["books"].find_one({"_id": ObjectId(book_id)})
    assert stored["authors"] == ["New Author"]
    assert "publisher" not in stored


def test_student_cannot_update_catalogue_metadata(client, monkeypatch):
    fake_database(monkeypatch)
    client.post("/api/auth/register", json={"full_name": "Regular Student", "email": "update-student@example.com", "password": "secure-password"})
    client.post("/api/auth/login", json={"email": "update-student@example.com", "password": "secure-password"})
    response = client.patch("/api/books/" + str(ObjectId()), json={"title": "Changed", "authors": ["Author"]})
    assert response.status_code == 403