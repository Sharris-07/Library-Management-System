"""Session authentication and role-based route protection."""
from functools import wraps

from flask import jsonify, session

from ..extensions import mongo
from ..repositories.user_repository import UserRepository


def get_authenticated_user():
    user_id = session.get("user_id")
    if not user_id or mongo.db is None:
        return None

    user = UserRepository(mongo.db).find_by_id(user_id)
    if user is None or not user.is_active:
        session.clear()
        return None
    return user


def roles_required(*allowed_roles):
    """Protect an endpoint for authenticated users with an allowed role."""
    def decorator(view_function):
        @wraps(view_function)
        def wrapped(*args, **kwargs):
            user = get_authenticated_user()
            if user is None:
                return jsonify({"error": "Authentication required."}), 401
            if user.role not in allowed_roles:
                return jsonify({"error": "You do not have permission to perform this action."}), 403
            return view_function(*args, **kwargs)
        return wrapped
    return decorator
