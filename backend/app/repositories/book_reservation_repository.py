"""MongoDB persistence for FIFO book reservations."""
from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, ReturnDocument


class BookReservationRepository:
    def __init__(self, database):
        self.books = database["books"]
        self.users = database["users"]
        self.copies = database["book_copies"]
        self.reservations = database["book_reservations"]
        self.loans = database["loans"]
        self.settings = database["system_settings"]

    @staticmethod
    def object_id(value):
        try:
            return ObjectId(value)
        except (InvalidId, TypeError):
            return None

    def find_book(self, book_id):
        oid = self.object_id(book_id)
        return self.books.find_one({"_id": oid}) if oid else None

    def find_user(self, user_id):
        oid = self.object_id(user_id)
        return self.users.find_one({"_id": oid}) if oid else None

    def find_active_student(self, user_id):
        oid = self.object_id(user_id)
        return self.users.find_one({"_id": oid, "role": "STUDENT", "is_active": True}) if oid else None

    def has_available_copy(self, book_id):
        return self.copies.find_one({"book_id": book_id, "status": "AVAILABLE"}) is not None

    def find_active_reservation(self, book_id, user_id):
        return self.reservations.find_one({
            "book_id": book_id, "user_id": user_id,
            "status": {"$in": ["WAITING", "READY_FOR_PICKUP"]},
        })

    def create(self, document):
        result = self.reservations.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def list_user_reservations(self, user_id):
        return list(self.reservations.find({"user_id": user_id}).sort("requested_at", -1))

    def list_book_reservations(self, book_id):
        return list(self.reservations.find({
            "book_id": book_id,
            "status": {"$in": ["WAITING", "READY_FOR_PICKUP"]},
        }).sort("requested_at", ASCENDING))

    def list_queue(self, book_id):
        return list(self.reservations.find({
            "book_id": book_id, "status": "WAITING",
        }).sort("requested_at", ASCENDING))

    def find_reservation(self, reservation_id):
        oid = self.object_id(reservation_id)
        return self.reservations.find_one({"_id": oid}) if oid else None

    def claim_reserved_copy_for_loan(self, copy_id, now):
        return self.copies.find_one_and_update(
            {"_id": copy_id, "status": "RESERVED"},
            {"$set": {"status": "ON_LOAN", "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    def restore_copy_reserved(self, copy_id, now):
        self.copies.update_one(
            {"_id": copy_id, "status": "ON_LOAN"},
            {"$set": {"status": "RESERVED", "updated_at": now}},
        )

    def create_loan(self, document):
        result = self.loans.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def delete_loan(self, loan_id):
        self.loans.delete_one({"_id": loan_id})

    def count_active_loans(self, user_id):
        return len(list(self.loans.find({"user_id": user_id, "status": "ACTIVE"})))

    def loan_period_days(self):
        setting = self.settings.find_one({"key": "loan_period_days"})
        value = setting.get("value") if setting else None
        return value if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 90 else 14

    def mark_fulfilled(self, reservation_id, now):
        return self.reservations.find_one_and_update(
            {"_id": reservation_id, "status": "READY_FOR_PICKUP"},
            {"$set": {"status": "FULFILLED", "fulfilled_at": now, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    def expire_ready_reservation(self, reservation_id, now):
        return self.reservations.find_one_and_update(
            {"_id": reservation_id, "status": "READY_FOR_PICKUP"},
            {"$set": {"status": "EXPIRED", "expired_at": now, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    def find_available_copy(self, book_id):
        return self.copies.find_one({"book_id": book_id, "status": "AVAILABLE"})

    def claim_copy(self, copy_id, now):
        return self.copies.find_one_and_update(
            {"_id": copy_id, "status": "AVAILABLE"},
            {"$set": {"status": "RESERVED", "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    def mark_ready(self, reservation_id, copy_id, now, hold_until):
        return self.reservations.find_one_and_update(
            {"_id": reservation_id, "status": "WAITING"},
            {"$set": {
                "status": "READY_FOR_PICKUP", "copy_id": copy_id,
                "allocated_at": now, "hold_until": hold_until, "updated_at": now,
            }},
            return_document=ReturnDocument.AFTER,
        )

    def cancel(self, reservation_id, user_id, now):
        return self.reservations.find_one_and_update(
            {"_id": reservation_id, "user_id": user_id,
             "status": {"$in": ["WAITING", "READY_FOR_PICKUP"]}},
            {"$set": {"status": "CANCELLED", "cancelled_at": now, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    def release_reserved_copy(self, copy_id, now):
        self.copies.update_one(
            {"_id": copy_id, "status": "RESERVED"},
            {"$set": {"status": "AVAILABLE", "updated_at": now}},
        )
