"""Business rules for administrator-managed staff accounts."""
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError
from werkzeug.security import generate_password_hash

from ..models.user import new_user_document
from ..repositories.user_repository import UserRepository


class UserService:
    STAFF_ROLES = {"LIBRARIAN", "RECEPTION"}

    def __init__(self, user_repository: UserRepository):
        self.users = user_repository

    @staticmethod
    def _public(user):
        return user.to_public_dict()

    def list_users(self, role=None, active=None):
        if role and role not in {"STUDENT", "LIBRARIAN", "RECEPTION", "ADMIN"}:
            raise ValueError("Invalid account role.")
        return [self._public_from_document(row) for row in self.users.list_users(role, active)]

    @staticmethod
    def _public_from_document(document):
        return {
            "id": str(document["_id"]),
            "email": document["email"],
            "full_name": document["full_name"],
            "role": document["role"],
            "student_id": document.get("student_id"),
            "is_active": document.get("is_active", False),
            "created_at": document.get("created_at").isoformat() if document.get("created_at") else None,
        }

    def list_members(self, search=None):
        """Return active student records only for authorized library staff."""
        members = [self._public_from_document(row) for row in self.users.list_users("STUDENT", True)]
        if search:
            term = search.strip().casefold()
            members = [member for member in members if term in member["full_name"].casefold()
                       or term in member["email"].casefold()
                       or term in str(member.get("student_id") or "").casefold()
                       or term in member["id"].casefold()]
        return members

    def create_staff(self, full_name, email, password, role):
        full_name = full_name.strip() if isinstance(full_name, str) else ""
        email = email.strip().lower() if isinstance(email, str) else ""
        password = password if isinstance(password, str) else ""
        role = role.strip().upper() if isinstance(role, str) else ""

        if len(full_name) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        if len(password) < 12:
            raise ValueError("Staff passwords must contain at least 12 characters.")
        if role not in self.STAFF_ROLES:
            raise ValueError("Only LIBRARIAN and RECEPTION accounts can be created here.")
        if self.users.find_by_email(email):
            raise ValueError("An account with this email already exists.")

        now = datetime.now(timezone.utc)
        document = new_user_document(email, generate_password_hash(password), full_name, now)
        document["role"] = role
        try:
            created = self.users.create(document)
        except DuplicateKeyError as exc:
            raise ValueError("An account with this email already exists.") from exc
        return created.to_public_dict()

    def reset_password(self, user_id, password):
        if not isinstance(password, str) or len(password) < 12:
            raise ValueError("A reset password must contain at least 12 characters.")
        user = self.users.find_by_id(user_id)
        if user is None:
            raise LookupError("User account was not found.")
        if user.role == "ADMIN":
            raise ValueError("Administrator passwords must be changed through the administrator account recovery process.")
        updated = self.users.update_user(user_id, {
            "password_hash": generate_password_hash(password),
            "updated_at": datetime.now(timezone.utc),
        })
        return updated.to_public_dict() if updated else None
    def set_active(self, user_id, is_active, actor_id):
        if not isinstance(is_active, bool):
            raise ValueError("is_active must be true or false.")
        user = self.users.find_by_id(user_id)
        if user is None:
            raise ValueError("User account was not found.")
        if user.id == actor_id and not is_active:
            raise ValueError("You cannot deactivate your own administrator account.")
        if user.role == "ADMIN" and user.is_active and not is_active:
            if self.users.count_active_admins() <= 1:
                raise ValueError("The last active administrator cannot be deactivated.")
        updated = self.users.update_user(user_id, {
            "is_active": is_active,
            "updated_at": datetime.now(timezone.utc),
        })
        return updated.to_public_dict() if updated else None
