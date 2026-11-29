"""MongoDB data-access operations for users."""
from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING

from ..models.user import User


class UserRepository:
    def __init__(self, database):
        self.collection = database["users"]

    def find_by_email(self, email):
        return self.collection.find_one({"email": email})

    def find_by_id(self, user_id):
        try:
            object_id = ObjectId(user_id)
        except (InvalidId, TypeError):
            return None

        document = self.collection.find_one({"_id": object_id})
        if document is None:
            return None
        return User.from_document(document)

    def create(self, document):
        result = self.collection.insert_one(document)
        document["_id"] = result.inserted_id
        return User.from_document(document)

    def list_users(self, role=None, active=None):
        filters = {}
        if role:
            filters["role"] = role
        if active is not None:
            filters["is_active"] = active
        return list(self.collection.find(filters).sort("full_name", ASCENDING))

    def update_user(self, user_id, updates):
        try:
            object_id = ObjectId(user_id)
        except (InvalidId, TypeError):
            return None
        result = self.collection.find_one_and_update(
            {"_id": object_id},
            {"$set": updates},
            return_document=True,
        )
        return User.from_document(result) if result else None

    def count_active_admins(self):
        return self.collection.count_documents({"role": "ADMIN", "is_active": True})
