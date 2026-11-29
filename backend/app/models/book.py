"""Catalogue domain objects and response serialization."""
from bson import ObjectId


def serialize_book(document):
    return {
        "id": str(document["_id"]),
        "title": document["title"],
        "authors": document["authors"],
        "isbn": document.get("isbn"),
        "publisher": document.get("publisher"),
        "publication_year": document.get("publication_year"),
        "category": document.get("category"),
        "description": document.get("description"),
        "language": document.get("language"),
    }


def serialize_copy(document):
    return {
        "id": str(document["_id"]),
        "accession_number": document["accession_number"],
        "library_id": str(document["library_id"]),
        "status": document["status"],
        "shelf_location": document.get("shelf_location"),
        "condition_note": document.get("condition_note"),
    }
