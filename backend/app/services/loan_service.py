"""Business rules for issuing and returning library copies."""
from datetime import datetime, timedelta, timezone

from pymongo.errors import DuplicateKeyError

from ..models.loan import serialize_loan


class LoanService:
    LOAN_PERIOD_DAYS = 14
    MAX_ACTIVE_LOANS = 5

    def __init__(self, repository):
        self.repository = repository

    def _serialize(self, loan):
        result = serialize_loan(loan)
        copy = self.repository.find_copy(result["copy_id"])
        if copy:
            result["accession_number"] = copy.get("accession_number")
            book = self.repository.find_book(str(copy.get("book_id")))
            result["book_title"] = book.get("title") if book else None
        return result

    def issue_copy(self, copy_id, student_id, staff_id):
        student = self.repository.find_active_student(student_id)
        if student is None:
            raise LookupError("Active student account not found.")
        if self.repository.count_active_loans(student["_id"]) >= self.MAX_ACTIVE_LOANS:
            raise ValueError("This student has reached the maximum of five active loans.")
        copy = self.repository.find_copy(copy_id)
        if copy is None:
            raise LookupError("Book copy not found.")
        if copy.get("status") != "AVAILABLE":
            raise ValueError("This copy is not available for loan.")

        now = datetime.now(timezone.utc)
        claimed = self.repository.mark_copy_on_loan(copy_id, now)
        if claimed is None:
            raise ValueError("This copy is no longer available. Refresh and try again.")

        document = {
            "copy_id": claimed["_id"],
            "user_id": student["_id"],
            "issued_by": self.repository.object_id(staff_id),
            "borrowed_at": now,
            "due_at": now + timedelta(days=self.repository.loan_period_days()),
            "status": "ACTIVE",
            "created_at": now,
            "updated_at": now,
        }
        try:
            if document["issued_by"] is None:
                raise ValueError("Invalid staff account.")
            created = self.repository.create_loan(document)
        except DuplicateKeyError as exc:
            self.repository.restore_copy_available(claimed["_id"], now)
            raise ValueError("This copy already has an active loan.") from exc
        except Exception:
            self.repository.restore_copy_available(claimed["_id"], now)
            raise
        return self._serialize(created)

    def return_copy(self, loan_id, staff_id):
        loan = self.repository.find_loan(loan_id)
        if loan is None:
            raise LookupError("Loan record not found.")
        if loan["status"] != "ACTIVE":
            raise ValueError("This loan has already been returned.")
        now = datetime.now(timezone.utc)
        closed = self.repository.close_loan(loan_id, staff_id, now)
        if closed is None:
            raise ValueError("Loan status changed. Refresh and try again.")
        self.repository.restore_copy_available(loan["copy_id"], now)
        return self._serialize(closed)

    def my_loans(self, student_id):
        user_oid = self.repository.object_id(student_id)
        if user_oid is None:
            return []
        return [self._serialize(item) for item in self.repository.list_user_loans(user_oid)]

    def list_loans(self, status=None):
        if status not in (None, "ACTIVE", "RETURNED"):
            raise ValueError("Status must be ACTIVE or RETURNED.")
        return [self._serialize(item) for item in self.repository.list_all_loans(status)]
