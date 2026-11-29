"""Administrator-only account provisioning and management endpoints."""
from flask import Blueprint, current_app, jsonify, request

from ..extensions import mongo
from ..repositories.user_repository import UserRepository
from ..services.user_service import UserService
from ..utils.auth import get_authenticated_user, roles_required

users_bp = Blueprint("users", __name__)


def _service():
    return UserService(UserRepository(mongo.db))


@users_bp.get("/users")
@roles_required("ADMIN")
def list_users():
    try:
        role = request.args.get("role")
        active_value = request.args.get("active")
        active = None
        if active_value is not None:
            if active_value.lower() not in {"true", "false"}:
                return jsonify({"error": "active must be true or false."}), 400
            active = active_value.lower() == "true"
        users = _service().list_users(role=role.upper() if role else None, active=active)
        return jsonify({"users": users, "count": len(users)}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("User list could not be loaded.")
        return jsonify({"error": "User accounts could not be loaded."}), 500


@users_bp.get("/members")
@roles_required("RECEPTION", "LIBRARIAN", "ADMIN")
def list_members():
    try:
        members = _service().list_members(request.args.get("q"))
        return jsonify({"members": members, "count": len(members)}), 200
    except Exception:
        current_app.logger.exception("Member lookup failed.")
        return jsonify({"error": "Member records could not be loaded."}), 500


@users_bp.post("/users/staff")
@roles_required("ADMIN")
def create_staff():
    data = request.get_json(silent=True) or {}
    try:
        user = _service().create_staff(
            full_name=data.get("full_name"),
            email=data.get("email"),
            password=data.get("password"),
            role=data.get("role"),
        )
        return jsonify({"message": "Staff account created successfully.", "user": user}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Staff account creation failed.")
        return jsonify({"error": "Staff account could not be created."}), 500


@users_bp.post("/users/<user_id>/password")
@roles_required("ADMIN")
def reset_user_password(user_id):
    data = request.get_json(silent=True) or {}
    try:
        user = _service().reset_password(user_id, data.get("password"))
        return jsonify({"message": "Account password reset successfully.", "user": user}), 200
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Account password reset failed.")
        return jsonify({"error": "Account password could not be reset."}), 500
@users_bp.patch("/users/<user_id>/status")
@roles_required("ADMIN")
def update_user_status(user_id):
    data = request.get_json(silent=True) or {}
    try:
        actor = get_authenticated_user()
        user = _service().set_active(user_id, data.get("is_active"), actor.id)
        return jsonify({"message": "Account status updated.", "user": user}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("User status update failed.")
        return jsonify({"error": "Account status could not be updated."}), 500
