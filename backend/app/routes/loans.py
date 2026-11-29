"""Book circulation endpoints for staff and students."""
from flask import Blueprint, current_app, jsonify, request

from ..extensions import mongo
from ..repositories.loan_repository import LoanRepository
from ..services.loan_service import LoanService
from ..utils.auth import get_authenticated_user, roles_required

loans_bp = Blueprint("loans", __name__)


def _service():
    return LoanService(LoanRepository(mongo.db))


@loans_bp.post("/loans/issue")
@roles_required("LIBRARIAN", "ADMIN")
def issue_loan():
    data = request.get_json(silent=True) or {}
    try:
        loan = _service().issue_copy(
            copy_id=data.get("copy_id"),
            student_id=data.get("student_id"),
            staff_id=get_authenticated_user().id,
        )
        return jsonify({"message": "Book issued successfully.", "loan": loan}), 201
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Book issue failed.")
        return jsonify({"error": "Book could not be issued."}), 500


@loans_bp.post("/loans/<loan_id>/return")
@roles_required("LIBRARIAN", "ADMIN")
def return_loan(loan_id):
    try:
        loan = _service().return_copy(loan_id, get_authenticated_user().id)
        return jsonify({"message": "Book returned successfully.", "loan": loan}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409
    except Exception:
        current_app.logger.exception("Book return failed.")
        return jsonify({"error": "Book could not be returned."}), 500


@loans_bp.get("/my/loans")
@roles_required("STUDENT")
def my_loans():
    try:
        return jsonify({"loans": _service().my_loans(get_authenticated_user().id)}), 200
    except Exception:
        current_app.logger.exception("Student loan history failed.")
        return jsonify({"error": "Loan history could not be loaded."}), 500


@loans_bp.get("/loans")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def list_loans():
    try:
        status = request.args.get("status")
        loans = _service().list_loans(status)
        return jsonify({"loans": loans}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Loan listing failed.")
        return jsonify({"error": "Loans could not be loaded."}), 500
