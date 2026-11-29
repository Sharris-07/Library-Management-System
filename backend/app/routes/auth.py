"""Authentication API endpoints."""
from flask import Blueprint, current_app, jsonify, request, session

from ..extensions import mongo
from ..repositories.user_repository import UserRepository
from ..services.auth_service import AuthService
from ..utils.auth import get_authenticated_user

auth_bp = Blueprint("auth", __name__)


def _auth_service():
    return AuthService(UserRepository(mongo.db))


@auth_bp.route("/auth/register", methods=["POST"])
def register():
    if mongo.db is None:
        return jsonify({"error": "Database is unavailable."}), 503

    data = request.get_json(silent=True) or {}
    try:
        user = _auth_service().register_student(
            full_name=data.get("full_name"),
            email=data.get("email"),
            password=data.get("password"),
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Student registration failed.")
        return jsonify({"error": "Registration could not be completed."}), 500

    return jsonify({
        "message": "Student account created successfully.",
        "user": user.to_public_dict(),
    }), 201


@auth_bp.route("/auth/login", methods=["POST"])
def login():
    if mongo.db is None:
        return jsonify({"error": "Database is unavailable."}), 503

    data = request.get_json(silent=True) or {}
    user = _auth_service().authenticate(
        email=data.get("email"),
        password=data.get("password"),
    )
    if user is None:
        return jsonify({"error": "Invalid email or password."}), 401

    session.clear()
    session["user_id"] = user.id
    session.permanent = True
    return jsonify({
        "message": "Login successful.",
        "user": user.to_public_dict(),
    }), 200


@auth_bp.route("/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logout successful."}), 200


@auth_bp.route("/auth/me", methods=["GET"])
def me():
    user = get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required."}), 401
    return jsonify({"user": user.to_public_dict()}), 200
