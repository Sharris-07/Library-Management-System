"""Fine and payment API endpoints."""
from flask import Blueprint, current_app, jsonify, request

from ..extensions import mongo
from ..repositories.fine_repository import FineRepository
from ..services.fine_service import FineService
from ..utils.auth import get_authenticated_user, roles_required

fines_bp = Blueprint("fines", __name__)


def _service():
    return FineService(FineRepository(mongo.db))


@fines_bp.post("/loans/<loan_id>/fine")
@roles_required("LIBRARIAN", "ADMIN")
def assess_fine(loan_id):
    try:
        fine = _service().assess_for_loan(loan_id)
        return jsonify({"fine": fine}), 201
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Fine assessment failed.")
        return jsonify({"error": "Fine could not be assessed."}), 500


@fines_bp.get("/my/fines")
@roles_required("STUDENT")
def my_fines():
    try:
        return jsonify({"fines": _service().my_fines(get_authenticated_user().id)}), 200
    except Exception:
        current_app.logger.exception("Student fine history failed.")
        return jsonify({"error": "Fines could not be loaded."}), 500


@fines_bp.get("/fines")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def list_fines():
    try:
        return jsonify({"fines": _service().list_fines(request.args.get("status"))}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Fine listing failed.")
        return jsonify({"error": "Fines could not be loaded."}), 500


@fines_bp.post("/fines/<fine_id>/payments")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def record_payment(fine_id):
    data = request.get_json(silent=True) or {}
    try:
        payment = _service().record_cash_payment(
            fine_id, get_authenticated_user().id, data.get("amount_cents"),
            data.get("idempotency_key"), data.get("receipt_number"),
        )
        return jsonify({"message": "Cash payment recorded.", "payment": payment}), 201
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Fine payment recording failed.")
        return jsonify({"error": "Payment could not be recorded."}), 500


@fines_bp.get("/fines/<fine_id>/payments")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def fine_payments(fine_id):
    try:
        fine = _service().repository.find_fine(fine_id)
        if fine is None:
            return jsonify({"error": "Fine record not found."}), 404
        from ..models.fine import serialize_payment
        return jsonify({"payments": [serialize_payment(p) for p in _service().repository.list_fine_payments(fine["_id"])]}), 200
    except Exception:
        current_app.logger.exception("Fine payment history failed.")
        return jsonify({"error": "Payment history could not be loaded."}), 500


@fines_bp.post("/fines/<fine_id>/waive")
@roles_required("LIBRARIAN", "ADMIN")
def waive_fine(fine_id):
    data = request.get_json(silent=True) or {}
    try:
        fine = _service().waive(fine_id, get_authenticated_user().id, data.get("reason"))
        return jsonify({"message": "Outstanding fine balance waived.", "fine": fine}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Fine waiver failed.")
        return jsonify({"error": "Fine could not be waived."}), 500
