"""MongoDB queries for books, copies, and library locations."""
from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, DESCENDING


class CatalogueRepository:
    def __init__(self, database):
        self.books = database["books"]
        self.copies = database["book_copies"]
        self.locations = database["library_locations"]

    def list_books(self, search=None, category=None, limit=50, offset=0):
        query = {}
        if search:
            query["$or"] = [
                {"title": {"$regex": search, "$options": "i"}},
                {"authors": {"$regex": search, "$options": "i"}},
                {"isbn": {"$regex": search, "$options": "i"}},
            ]
        if category:
            query["category"] = {"$regex": f"^{category}$", "$options": "i"}
        cursor = self.books.find(query).sort("title", ASCENDING).skip(offset).limit(limit)
        return list(cursor)

    def find_book(self, book_id):
        try:
            return self.books.find_one({"_id": ObjectId(book_id)})
        except (InvalidId, TypeError):
            return None

    def create_book(self, document):
        result = self.books.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def update_book(self, book_id, updates, unset_fields=None):
        try:
            oid = ObjectId(book_id)
        except (InvalidId, TypeError):
            return None
        update = {"$set": updates}
        if unset_fields:
            update["$unset"] = {field: "" for field in unset_fields}
        self.books.update_one({"_id": oid}, update)
        return self.books.find_one({"_id": oid})

    def list_copies(self, book_id):
        return list(self.copies.find({"book_id": ObjectId(book_id)}).sort("accession_number", ASCENDING))

    def find_location(self, location_id):
        try:
            return self.locations.find_one({"_id": ObjectId(location_id), "is_active": True})
        except (InvalidId, TypeError):
            return None

    def create_copy(self, document):
        result = self.copies.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def list_locations(self):
        return list(self.locations.find({"is_active": True}).sort("name", ASCENDING))
