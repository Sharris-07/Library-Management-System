"""Business rules for student registration and login."""
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

from ..models.user import new_user_document
from ..repositories.user_repository import UserRepository


class AuthService:
    def __init__(self, user_repository: UserRepository):
        self.users = user_repository

    @staticmethod
    def normalize_email(email):
        return email.strip().lower()

    def register_student(self, full_name, email, password):
        full_name = (full_name or "").strip()
        email = self.normalize_email(email or "")
        password = password or ""

        if len(full_name) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        if len(password) < 8:
            raise ValueError("Password must contain at least 8 characters.")

        now = datetime.now(timezone.utc)
        document = new_user_document(
            email=email,
            password_hash=generate_password_hash(password),
            full_name=full_name,
            now=now,
        )
        try:
            return self.users.create(document)
        except DuplicateKeyError as exc:
            raise ValueError("An account with this email already exists.") from exc

    def authenticate(self, email, password):
        email = self.normalize_email(email or "")
        document = self.users.find_by_email(email)
        if not document:
            return None
        if not document.get("is_active", False):
            return None
        if not check_password_hash(document.get("password_hash", ""), password or ""):
            return None
        from ..models.user import User
        return User.from_document(document)
