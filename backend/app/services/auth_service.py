"""Business rules for student registration and login."""
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

from ..models.user import User, new_user_document
from ..repositories.user_repository import UserRepository


class AuthService:
    def __init__(self, user_repository: UserRepository):
        self.users = user_repository

    @staticmethod
    def normalize_email(email):
        if not isinstance(email, str):
            return ""
        return email.strip().lower()

    def register_student(self, full_name, email, password):
        full_name = full_name.strip() if isinstance(full_name, str) else ""
        email = self.normalize_email(email)
        password = password if isinstance(password, str) else ""

        if len(full_name) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        if len(password) < 8:
            raise ValueError("Password must contain at least 8 characters.")
        if self.users.find_by_email(email):
            raise ValueError("An account with this email already exists.")

        now = datetime.now(timezone.utc)
        document = new_user_document(email, generate_password_hash(password), full_name, now)
        try:
            return self.users.create(document)
        except DuplicateKeyError as exc:
            raise ValueError("An account with this email already exists.") from exc

    def authenticate(self, email, password):
        email = self.normalize_email(email)
        password = password if isinstance(password, str) else ""
        document = self.users.find_by_email(email)
        if not document or not document.get("is_active", False):
            return None
        if not check_password_hash(document.get("password_hash", ""), password):
            return None
        return User.from_document(document)
