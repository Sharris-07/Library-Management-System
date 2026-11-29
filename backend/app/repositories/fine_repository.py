"""MongoDB repository for fines and cash payments."""
from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING


class FineRepository:
    def __init__(self, database):
        self.loans = database["loans"]
        self.fines = database["fines"]
        self.payments = database["payments"]
        self.settings = database["system_settings"]

    @staticmethod
    def object_id(value):
        try:
            return ObjectId(value)
        except (InvalidId, TypeError):
            return None

    def find_loan(self, loan_id):
        oid = self.object_id(loan_id)
        return self.loans.find_one({"_id": oid}) if oid else None

    def find_fine_by_loan(self, loan_id):
        return self.fines.find_one({"loan_id": loan_id})

    def find_fine(self, fine_id):
        oid = self.object_id(fine_id)
        return self.fines.find_one({"_id": oid}) if oid else None

    def create_fine(self, document):
        result = self.fines.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def daily_rate_cents(self):
        setting = self.settings.find_one({"key": "fine_daily_rate_cents"})
        if setting and isinstance(setting.get("value"), int) and setting["value"] >= 0:
            return setting["value"]
        return 50

    def list_user_fines(self, user_id):
        return list(self.fines.find({"user_id": user_id}).sort("created_at", DESCENDING))

    def list_all_fines(self, status=None):
        query = {"status": status} if status else {}
        return list(self.fines.find(query).sort("created_at", DESCENDING))

    def find_payment_by_key(self, key):
        return self.payments.find_one({"idempotency_key": key})

    def create_payment(self, document):
        result = self.payments.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def update_fine_payment(self, fine_id, previous_paid, new_paid, status, now):
        return self.fines.update_one(
            {"_id": fine_id, "amount_paid_cents": previous_paid, "status": {"$in": ["UNPAID", "PARTIALLY_PAID"]}},
            {"$set": {"amount_paid_cents": new_paid, "status": status, "updated_at": now}},
        )

    def rollback_fine_payment(self, fine_id, new_paid, previous_paid, old_status, now):
        self.fines.update_one(
            {"_id": fine_id, "amount_paid_cents": new_paid},
            {"$set": {"amount_paid_cents": previous_paid, "status": old_status, "updated_at": now}},
        )

    def list_fine_payments(self, fine_id):
        return list(self.payments.find({"fine_id": fine_id, "status": "RECORDED"}).sort("paid_at", DESCENDING))

    def waive_fine(self, fine_id, remaining, staff_id, reason, now):
        return self.fines.find_one_and_update(
            {"_id": fine_id, "status": {"$in": ["UNPAID", "PARTIALLY_PAID"]}},
            {"$set": {
                "waived_amount_cents": remaining, "waived_by": staff_id,
                "waiver_reason": reason, "waived_at": now,
                "status": "WAIVED", "updated_at": now,
            }},
            return_document=True,
        )
