"""Book reservation endpoints."""
from flask import Blueprint, current_app, jsonify

from ..extensions import mongo
from ..repositories.book_reservation_repository import BookReservationRepository
from ..services.book_reservation_service import BookReservationService
from ..utils.auth import get_authenticated_user, roles_required

book_reservations_bp = Blueprint("book_reservations", __name__)


def _service():
    return BookReservationService(BookReservationRepository(mongo.db))


@book_reservations_bp.post("/books/<book_id>/reservations")
@roles_required("STUDENT")
def reserve_book(book_id):
    try:
        reservation = _service().reserve(book_id, get_authenticated_user().id)
        return jsonify({"message": "Reservation added to the waiting queue.", "reservation": reservation}), 201
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Book reservation failed.")
        return jsonify({"error": "Reservation could not be created."}), 500


@book_reservations_bp.get("/my/reservations")
@roles_required("STUDENT")
def my_reservations():
    try:
        return jsonify({"reservations": _service().my_reservations(get_authenticated_user().id)}), 200
    except Exception:
        current_app.logger.exception("Student reservation history failed.")
        return jsonify({"error": "Reservations could not be loaded."}), 500


@book_reservations_bp.post("/reservations/<reservation_id>/cancel")
@roles_required("STUDENT")
def cancel_reservation(reservation_id):
    try:
        reservation = _service().cancel(reservation_id, get_authenticated_user().id)
        return jsonify({"message": "Reservation cancelled.", "reservation": reservation}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Reservation cancellation failed.")
        return jsonify({"error": "Reservation could not be cancelled."}), 500


@book_reservations_bp.post("/reservations/<reservation_id>/fulfill")
@roles_required("LIBRARIAN", "ADMIN")
def fulfill_reservation(reservation_id):
    try:
        result = _service().fulfill(reservation_id, get_authenticated_user().id)
        return jsonify({"message": "Reservation collected and book issued.", **result}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Reservation pickup failed.")
        return jsonify({"error": "Reservation could not be fulfilled."}), 500
@book_reservations_bp.get("/books/<book_id>/reservations")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def reservation_queue(book_id):
    try:
        return jsonify({"reservations": _service().queue(book_id)}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception:
        current_app.logger.exception("Reservation queue query failed.")
        return jsonify({"error": "Reservation queue could not be loaded."}), 500


@book_reservations_bp.post("/books/<book_id>/reservations/allocate-next")
@roles_required("LIBRARIAN", "ADMIN")
def allocate_next_reservation(book_id):
    try:
        reservation = _service().allocate_next(book_id)
        return jsonify({"message": "Copy allocated to the next reservation.", "reservation": reservation}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Reservation allocation failed.")
        return jsonify({"error": "Reservation could not be allocated."}), 500
