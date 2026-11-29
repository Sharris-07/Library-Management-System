"""Fine assessment, cash payment, and waiver business rules."""
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from ..models.fine import serialize_fine, serialize_payment


class FineService:
    CURRENCY = "EUR"

    def __init__(self, repository):
        self.repository = repository

    def assess_for_loan(self, loan_id):
        loan = self.repository.find_loan(loan_id)
        if loan is None:
            raise LookupError("Loan record not found.")
        if loan.get("status") != "RETURNED" or loan.get("returned_at") is None:
            raise ValueError("A fine can only be assessed after the loan is returned.")
        existing = self.repository.find_fine_by_loan(loan["_id"])
        if existing:
            return serialize_fine(existing)

        end = loan.get("returned_at") if loan.get("status") == "RETURNED" else datetime.now(timezone.utc)
        due = loan["due_at"]
        if end.tzinfo is None and due.tzinfo is not None:
            end = end.replace(tzinfo=timezone.utc)
        if due.tzinfo is None and end.tzinfo is not None:
            due = due.replace(tzinfo=timezone.utc)
        days_overdue = max(0, int((end - due).total_seconds() // 86400))
        rate = self.repository.daily_rate_cents()
        amount = days_overdue * rate
        if amount == 0:
            raise ValueError("This loan has no overdue fine to assess.")

        now = datetime.now(timezone.utc)
        document = {
            "loan_id": loan["_id"], "user_id": loan["user_id"],
            "assessed_amount_cents": amount, "amount_paid_cents": 0,
            "currency": self.CURRENCY, "daily_rate_cents": rate,
            "days_overdue": days_overdue, "assessed_through": end,
            "status": "UNPAID", "created_at": now, "updated_at": now,
        }
        try:
            return serialize_fine(self.repository.create_fine(document))
        except DuplicateKeyError:
            return serialize_fine(self.repository.find_fine_by_loan(loan["_id"]))

    def my_fines(self, user_id):
        oid = self.repository.object_id(user_id)
        if oid is None:
            return []
        return [serialize_fine(item) for item in self.repository.list_user_fines(oid)]

    def list_fines(self, status=None):
        allowed = (None, "UNPAID", "PARTIALLY_PAID", "PAID", "WAIVED")
        if status not in allowed:
            raise ValueError("Invalid fine status.")
        return [serialize_fine(item) for item in self.repository.list_all_fines(status)]

    def record_cash_payment(self, fine_id, staff_id, amount_cents, idempotency_key, receipt_number=None):
        if not isinstance(amount_cents, int) or isinstance(amount_cents, bool) or amount_cents <= 0:
            raise ValueError("Payment amount must be a positive whole number of cents.")
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("An idempotency key is required.")
        prior = self.repository.find_payment_by_key(idempotency_key.strip())
        if prior:
            return serialize_payment(prior)

        fine = self.repository.find_fine(fine_id)
        if fine is None:
            raise LookupError("Fine record not found.")
        if fine["status"] not in ("UNPAID", "PARTIALLY_PAID"):
            raise ValueError("This fine is not payable.")
        outstanding = fine["assessed_amount_cents"] - fine.get("amount_paid_cents", 0) - fine.get("waived_amount_cents", 0)
        if amount_cents > outstanding:
            raise ValueError("Payment exceeds the outstanding fine balance.")

        now = datetime.now(timezone.utc)
        previous_paid = fine.get("amount_paid_cents", 0)
        new_paid = previous_paid + amount_cents
        new_status = "PAID" if new_paid + fine.get("waived_amount_cents", 0) == fine["assessed_amount_cents"] else "PARTIALLY_PAID"
        result = self.repository.update_fine_payment(fine["_id"], previous_paid, new_paid, new_status, now)
        if not result or getattr(result, "modified_count", 1) == 0:
            raise ValueError("Fine balance changed. Refresh and retry the payment.")
        payment = {
            "fine_id": fine["_id"], "user_id": fine["user_id"],
            "received_by": self.repository.object_id(staff_id),
            "amount_cents": amount_cents, "currency": fine.get("currency", self.CURRENCY),
            "method": "CASH", "status": "RECORDED", "paid_at": now,
            "idempotency_key": idempotency_key.strip(), "created_at": now,
        }
        if receipt_number:
            payment["receipt_number"] = str(receipt_number).strip()
        try:
            return serialize_payment(self.repository.create_payment(payment))
        except Exception:
            self.repository.rollback_fine_payment(fine["_id"], new_paid, previous_paid, fine["status"], now)
            raise

    def waive(self, fine_id, staff_id, reason):
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("A reason is required to waive a fine.")
        fine = self.repository.find_fine(fine_id)
        if fine is None:
            raise LookupError("Fine record not found.")
        outstanding = fine["assessed_amount_cents"] - fine.get("amount_paid_cents", 0) - fine.get("waived_amount_cents", 0)
        if outstanding <= 0 or fine["status"] not in ("UNPAID", "PARTIALLY_PAID"):
            raise ValueError("This fine has no outstanding balance to waive.")
        staff_oid = self.repository.object_id(staff_id)
        updated = self.repository.waive_fine(fine["_id"], outstanding, staff_oid, reason.strip(), datetime.now(timezone.utc))
        if updated is None:
            raise ValueError("Fine status changed. Refresh and try again.")
        return serialize_fine(updated)
