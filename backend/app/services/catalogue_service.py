"""Catalogue validation and business operations."""
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from ..models.book import serialize_book, serialize_copy


class CatalogueService:
    def __init__(self, repository):
        self.repository = repository

    def browse(self, search=None, category=None, limit=50, offset=0):
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100.")
        if offset < 0:
            raise ValueError("Offset cannot be negative.")
        books = self.repository.list_books(search, category, limit, offset)
        return [serialize_book(book) for book in books]

    def get_book(self, book_id):
        book = self.repository.find_book(book_id)
        if book is None:
            return None
        copies = self.repository.list_copies(str(book["_id"]))
        result = serialize_book(book)
        result["copies"] = [serialize_copy(copy) for copy in copies]
        result["availability"] = {
            "total_copies": len(copies),
            "available_copies": sum(1 for copy in copies if copy["status"] == "AVAILABLE"),
        }
        return result

    def create_book(self, data):
        title = data.get("title", "").strip() if isinstance(data.get("title"), str) else ""
        authors = data.get("authors")
        if isinstance(authors, str):
            authors = [author.strip() for author in authors.split(",") if author.strip()]
        if not isinstance(authors, list):
            authors = []
        authors = [author.strip() for author in authors if isinstance(author, str) and author.strip()]
        if not title:
            raise ValueError("Book title is required.")
        if not authors:
            raise ValueError("At least one author is required.")

        document = {
            "title": title,
            "authors": authors,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        for field in ("isbn", "publisher", "category", "description", "language"):
            value = data.get(field)
            if value is not None and str(value).strip():
                document[field] = str(value).strip()
        year = data.get("publication_year")
        if year not in (None, ""):
            try:
                year = int(year)
            except (TypeError, ValueError):
                raise ValueError("Publication year must be a whole number.")
            if not 1400 <= year <= datetime.now().year + 1:
                raise ValueError("Publication year is outside the accepted range.")
            document["publication_year"] = year

        try:
            created = self.repository.create_book(document)
        except DuplicateKeyError as exc:
            raise ValueError("A book with this ISBN already exists.") from exc
        return serialize_book(created)

    def update_book(self, book_id, data):
        existing = self.repository.find_book(book_id)
        if existing is None:
            raise LookupError("Book not found.")
        title = data.get("title", existing.get("title"))
        title = title.strip() if isinstance(title, str) else ""
        authors = data.get("authors", existing.get("authors", []))
        if isinstance(authors, str):
            authors = [author.strip() for author in authors.split(",") if author.strip()]
        if not title:
            raise ValueError("Book title is required.")
        if not isinstance(authors, list):
            raise ValueError("Authors must be provided as a list or comma-separated text.")
        authors = [author.strip() for author in authors if isinstance(author, str) and author.strip()]
        if not authors:
            raise ValueError("At least one author is required.")
        updates = {"title": title, "authors": authors, "updated_at": datetime.now(timezone.utc)}
        unset_fields = []
        for field in ("isbn", "publisher", "category", "description", "language"):
            if field in data:
                value = data[field]
                if value is not None and str(value).strip():
                    updates[field] = str(value).strip()
                else:
                    unset_fields.append(field)
        if "publication_year" in data:
            year = data["publication_year"]
            if year in (None, ""):
                unset_fields.append("publication_year")
            else:
                try:
                    year = int(year)
                except (TypeError, ValueError):
                    raise ValueError("Publication year must be a whole number.")
                if not 1400 <= year <= datetime.now().year + 1:
                    raise ValueError("Publication year is outside the accepted range.")
                updates["publication_year"] = year
        try:
            updated = self.repository.update_book(book_id, updates, unset_fields)
        except DuplicateKeyError as exc:
            raise ValueError("A book with this ISBN already exists.") from exc
        return serialize_book(updated) if updated else None
    def add_copy(self, book_id, data):
        book = self.repository.find_book(book_id)
        if book is None:
            raise LookupError("Book not found.")
        library_id = data.get("library_id")
        if not library_id or self.repository.find_location(library_id) is None:
            raise ValueError("A valid active library location is required.")
        accession = data.get("accession_number")
        accession = accession.strip() if isinstance(accession, str) else ""
        if not accession:
            raise ValueError("Accession number is required.")
        now = datetime.now(timezone.utc)
        document = {
            "book_id": book["_id"],
            "library_id": self.repository.find_location(library_id)["_id"],
            "accession_number": accession,
            "status": "AVAILABLE",
            "created_at": now,
            "updated_at": now,
        }
        for field in ("shelf_location", "condition_note"):
            value = data.get(field)
            if isinstance(value, str) and value.strip():
                document[field] = value.strip()
        try:
            created = self.repository.create_copy(document)
        except DuplicateKeyError as exc:
            raise ValueError("This accession number is already in use.") from exc
        return serialize_copy(created)

    def list_locations(self):
        return [
            {"id": str(location["_id"]), "name": location["name"], "code": location["code"], "address": location["address"]}
            for location in self.repository.list_locations()
        ]
