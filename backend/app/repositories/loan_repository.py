"""MongoDB repository for physical-copy circulation."""
from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING, ReturnDocument


class LoanRepository:
    def __init__(self, database):
        self.loans = database["loans"]
        self.copies = database["book_copies"]
        self.users = database["users"]
        self.settings = database["system_settings"]
        self.books = database["books"]

    @staticmethod
    def object_id(value):
        try:
            return ObjectId(value)
        except (InvalidId, TypeError):
            return None

    def loan_period_days(self):
        setting = self.settings.find_one({"key": "loan_period_days"})
        value = setting.get("value") if setting else None
        return value if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 90 else 14

    def find_active_student(self, user_id):
        oid = self.object_id(user_id)
        if oid is None:
            return None
        return self.users.find_one({"_id": oid, "role": "STUDENT", "is_active": True})

    def find_copy(self, copy_id):
        oid = self.object_id(copy_id)
        return self.copies.find_one({"_id": oid}) if oid else None

    def find_book(self, book_id):
        oid = self.object_id(book_id)
        return self.books.find_one({"_id": oid}) if oid else None

    def mark_copy_on_loan(self, copy_id, now):
        oid = self.object_id(copy_id)
        if oid is None:
            return None
        return self.copies.find_one_and_update(
            {"_id": oid, "status": "AVAILABLE"},
            {"$set": {"status": "ON_LOAN", "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    def restore_copy_available(self, copy_id, now):
        oid = self.object_id(copy_id)
        if oid is not None:
            self.copies.update_one(
                {"_id": oid, "status": "ON_LOAN"},
                {"$set": {"status": "AVAILABLE", "updated_at": now}},
            )

    def create_loan(self, document):
        result = self.loans.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def find_loan(self, loan_id):
        oid = self.object_id(loan_id)
        return self.loans.find_one({"_id": oid}) if oid else None

    def close_loan(self, loan_id, staff_id, now):
        oid = self.object_id(loan_id)
        staff_oid = self.object_id(staff_id)
        if oid is None or staff_oid is None:
            return None
        return self.loans.find_one_and_update(
            {"_id": oid, "status": "ACTIVE"},
            {"$set": {
                "status": "RETURNED", "returned_at": now,
                "received_by": staff_oid, "updated_at": now,
            }},
            return_document=ReturnDocument.AFTER,
        )

    def count_active_loans(self, user_id):
        oid = user_id if isinstance(user_id, ObjectId) else self.object_id(user_id)
        if oid is None:
            return 0
        return len(list(self.loans.find({"user_id": oid, "status": "ACTIVE"})))

    def list_user_loans(self, user_id):
        return list(self.loans.find({"user_id": user_id}).sort("borrowed_at", DESCENDING))

    def list_all_loans(self, status=None):
        query = {"status": status} if status else {}
        return list(self.loans.find(query).sort("borrowed_at", DESCENDING))
