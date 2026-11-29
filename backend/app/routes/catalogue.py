"""Book catalogue and physical-copy API."""
from flask import Blueprint, current_app, jsonify, request

from ..extensions import mongo
from ..repositories.catalogue_repository import CatalogueRepository
from ..services.catalogue_service import CatalogueService
from ..utils.auth import roles_required

catalogue_bp = Blueprint("catalogue", __name__)


def _service():
    return CatalogueService(CatalogueRepository(mongo.db))


@catalogue_bp.get("/books")
def list_books():
    try:
        limit = int(request.args.get("limit", 50))
        offset = int(request.args.get("offset", 0))
        books = _service().browse(
            search=request.args.get("q", "").strip() or None,
            category=request.args.get("category", "").strip() or None,
            limit=limit,
            offset=offset,
        )
        return jsonify({"books": books, "limit": limit, "offset": offset}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Book catalogue query failed.")
        return jsonify({"error": "Catalogue could not be loaded."}), 500


@catalogue_bp.get("/books/<book_id>")
def get_book(book_id):
    try:
        book = _service().get_book(book_id)
        if book is None:
            return jsonify({"error": "Book not found."}), 404
        return jsonify({"book": book}), 200
    except Exception:
        current_app.logger.exception("Book detail query failed.")
        return jsonify({"error": "Book details could not be loaded."}), 500


@catalogue_bp.post("/books")
@roles_required("LIBRARIAN", "ADMIN")
def create_book():
    try:
        book = _service().create_book(request.get_json(silent=True) or {})
        return jsonify({"message": "Book created.", "book": book}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Book creation failed.")
        return jsonify({"error": "Book could not be created."}), 500


@catalogue_bp.patch("/books/<book_id>")
@roles_required("LIBRARIAN", "ADMIN")
def update_book(book_id):
    try:
        book = _service().update_book(book_id, request.get_json(silent=True) or {})
        return jsonify({"message": "Book details updated.", "book": book}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Book update failed.")
        return jsonify({"error": "Book details could not be updated."}), 500
@catalogue_bp.post("/books/<book_id>/copies")
@roles_required("LIBRARIAN", "ADMIN")
def add_copy(book_id):
    try:
        copy = _service().add_copy(book_id, request.get_json(silent=True) or {})
        return jsonify({"message": "Book copy added.", "copy": copy}), 201
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Book copy creation failed.")
        return jsonify({"error": "Book copy could not be created."}), 500


@catalogue_bp.get("/libraries")
def list_libraries():
    try:
        return jsonify({"libraries": _service().list_locations()}), 200
    except Exception:
        current_app.logger.exception("Library location query failed.")
        return jsonify({"error": "Library locations could not be loaded."}), 500
