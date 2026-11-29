"""Library entry slot and booking endpoints."""
from flask import Blueprint, current_app, jsonify, request

from ..extensions import mongo
from ..repositories.entry_booking_repository import EntryBookingRepository
from ..services.entry_booking_service import EntryBookingService
from ..utils.auth import get_authenticated_user, roles_required

entry_booking_bp = Blueprint("entry_booking", __name__)


def _service():
    return EntryBookingService(EntryBookingRepository(mongo.db))


@entry_booking_bp.get("/entry-slots")
def list_entry_slots():
    try:
        return jsonify({"slots": _service().list_open_slots()}), 200
    except Exception:
        current_app.logger.exception("Entry slot listing failed.")
        return jsonify({"error": "Entry slots could not be loaded."}), 500


@entry_booking_bp.get("/entry-slots/manage")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def staff_entry_slots():
    try:
        return jsonify({"slots": _service().staff_slots()}), 200
    except Exception:
        current_app.logger.exception("Staff entry slot listing failed.")
        return jsonify({"error": "Entry slots could not be loaded."}), 500


@entry_booking_bp.get("/entry-slots/<slot_id>/bookings")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def staff_slot_bookings(slot_id):
    try:
        return jsonify(_service().slot_bookings(slot_id)), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception:
        current_app.logger.exception("Entry slot booking list failed.")
        return jsonify({"error": "Bookings could not be loaded."}), 500


@entry_booking_bp.post("/entry-slots")
@roles_required("LIBRARIAN", "ADMIN")
def create_entry_slot():
    try:
        slot = _service().create_slot(request.get_json(silent=True) or {})
        return jsonify({"message": "Entry slot created.", "slot": slot}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Entry slot creation failed.")
        return jsonify({"error": "Entry slot could not be created."}), 500


@entry_booking_bp.patch("/entry-slots/<slot_id>/status")
@roles_required("LIBRARIAN", "ADMIN")
def change_entry_slot_status(slot_id):
    try:
        status = (request.get_json(silent=True) or {}).get("status")
        slot = _service().change_slot_status(slot_id, status)
        return jsonify({"message": "Entry slot updated.", "slot": slot}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Entry slot update failed.")
        return jsonify({"error": "Entry slot could not be updated."}), 500


@entry_booking_bp.post("/entry-slots/<slot_id>/bookings")
@roles_required("STUDENT")
def book_entry_slot(slot_id):
    user = get_authenticated_user()
    try:
        booking = _service().book_slot(slot_id, user.id)
        return jsonify({"message": "Entry booking confirmed.", "booking": booking}), 201
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Entry booking failed.")
        return jsonify({"error": "Entry booking could not be completed."}), 500


@entry_booking_bp.get("/my/bookings")
@roles_required("STUDENT")
def my_entry_bookings():
    user = get_authenticated_user()
    try:
        return jsonify({"bookings": _service().my_bookings(user.id)}), 200
    except Exception:
        current_app.logger.exception("Booking history query failed.")
        return jsonify({"error": "Bookings could not be loaded."}), 500


@entry_booking_bp.post("/bookings/<booking_id>/cancel")
@roles_required("STUDENT")
def cancel_entry_booking(booking_id):
    user = get_authenticated_user()
    try:
        booking = _service().cancel_booking(booking_id, user.id)
        return jsonify({"message": "Booking cancelled.", "booking": booking}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Booking cancellation failed.")
        return jsonify({"error": "Booking could not be cancelled."}), 500


@entry_booking_bp.post("/bookings/<booking_id>/check-in")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def check_in_booking(booking_id):
    user = get_authenticated_user()
    try:
        booking = _service().record_attendance(booking_id, user.id, "CHECKED_IN")
        return jsonify({"message": "Student checked in.", "booking": booking}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Booking check-in failed.")
        return jsonify({"error": "Student could not be checked in."}), 500


@entry_booking_bp.post("/bookings/<booking_id>/no-show")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def mark_no_show(booking_id):
    user = get_authenticated_user()
    try:
        booking = _service().record_attendance(booking_id, user.id, "NO_SHOW")
        return jsonify({"message": "No-show recorded.", "booking": booking}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("No-show update failed.")
        return jsonify({"error": "No-show could not be recorded."}), 500
