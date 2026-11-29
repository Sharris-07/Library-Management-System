"""Create the first LMS administrator from an interactive local terminal.

Run from the repository root with:
    python -m backend.create_admin

This command refuses to create another administrator once any ADMIN account exists.
"""
from datetime import datetime, timezone
from getpass import getpass
import re
import sys

from werkzeug.security import generate_password_hash

from backend.app import create_app
from backend.app.extensions import mongo
from backend.app.models.user import new_user_document


def main():
    app = create_app()
    try:
        with app.app_context():
            existing = mongo.db["users"].count_documents({"role": "ADMIN"})
            if existing:
                print("An administrator account already exists. No account was created.")
                return 1

            full_name = input("Administrator full name: ").strip()
            email = input("Administrator email: ").strip().lower()
            if len(full_name) < 2 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
                print("Enter a valid full name and email address.")
                return 1

            password = getpass("Password (minimum 12 characters): ")
            confirmation = getpass("Confirm password: ")
            if len(password) < 12:
                print("Administrator password must contain at least 12 characters.")
                return 1
            if password != confirmation:
                print("Passwords do not match.")
                return 1
            if mongo.db["users"].find_one({"email": email}):
                print("An account with this email already exists.")
                return 1

            now = datetime.now(timezone.utc)
            document = new_user_document(email, generate_password_hash(password), full_name, now)
            document["role"] = "ADMIN"
            mongo.db["users"].insert_one(document)
            print("Administrator account created. You can now sign in at /login.")
            return 0
    finally:
        mongo.close()


if __name__ == "__main__":
    sys.exit(main())
