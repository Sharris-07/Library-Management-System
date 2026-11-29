"""Business rules for student reservations and staff allocation."""
from datetime import datetime, timedelta, timezone

from pymongo.errors import DuplicateKeyError

from ..models.book_reservation import serialize_reservation
from ..models.loan import serialize_loan


class BookReservationService:
    HOLD_DAYS = 3

    def __init__(self, repository):
        self.repository = repository

    def _expire_if_due(self, reservation, now=None):
        if reservation.get("status") != "READY_FOR_PICKUP":
            return reservation
        now = now or datetime.now(timezone.utc)
        hold_until = reservation.get("hold_until")
        if hold_until and hold_until.tzinfo is None:
            hold_until = hold_until.replace(tzinfo=timezone.utc)
        if hold_until and now > hold_until:
            expired = self.repository.expire_ready_reservation(reservation["_id"], now)
            if expired:
                self.repository.release_reserved_copy(reservation["copy_id"], now)
                return expired
        return reservation

    def reserve(self, book_id, student_id):
        book = self.repository.find_book(book_id)
        if book is None:
            raise LookupError("Book not found.")
        student = self.repository.find_active_student(student_id)
        if student is None:
            raise LookupError("Active student account not found.")
        if self.repository.has_available_copy(book["_id"]):
            raise ValueError("A copy is currently available. Borrow it instead of joining the reservation queue.")
        if self.repository.find_active_reservation(book["_id"], student["_id"]):
            raise ValueError("You already have an active reservation for this book.")

        now = datetime.now(timezone.utc)
        document = {
            "book_id": book["_id"], "user_id": student["_id"], "status": "WAITING",
            "requested_at": now, "created_at": now, "updated_at": now,
        }
        try:
            return serialize_reservation(self.repository.create(document))
        except DuplicateKeyError as exc:
            raise ValueError("You already have an active reservation for this book.") from exc

    def my_reservations(self, student_id):
        user_oid = self.repository.object_id(student_id)
        if user_oid is None:
            return []
        results = []
        for item in self.repository.list_user_reservations(user_oid):
            item = self._expire_if_due(item)
            reservation = serialize_reservation(item)
            book = self.repository.find_book(reservation["book_id"])
            reservation["book_title"] = book.get("title") if book else None
            results.append(reservation)
        return results

    def cancel(self, reservation_id, student_id):
        reservation_oid = self.repository.object_id(reservation_id)
        user_oid = self.repository.object_id(student_id)
        if reservation_oid is None or user_oid is None:
            raise LookupError("Reservation not found.")
        existing = self.repository.find_reservation(str(reservation_oid))
        if existing is None or existing.get("user_id") != user_oid:
            raise LookupError("Active reservation not found for this student.")

        now = datetime.now(timezone.utc)
        existing = self._expire_if_due(existing, now)
        if existing.get("status") == "EXPIRED":
            raise ValueError("The pickup hold has expired. This reservation is already expired.")

        reservation = self.repository.cancel(reservation_oid, user_oid, now)
        if reservation is None:
            raise LookupError("Active reservation not found for this student.")
        if reservation.get("copy_id"):
            self.repository.release_reserved_copy(reservation["copy_id"], now)
        return serialize_reservation(reservation)

    def queue(self, book_id):
        book = self.repository.find_book(book_id)
        if book is None:
            raise LookupError("Book not found.")
        now = datetime.now(timezone.utc)
        for item in self.repository.list_book_reservations(book["_id"]):
            self._expire_if_due(item, now)
        results = []
        for item in self.repository.list_book_reservations(book["_id"]):
            reservation = serialize_reservation(item)
            member = self.repository.find_user(reservation["user_id"])
            reservation["member"] = {
                "id": str(member["_id"]),
                "full_name": member.get("full_name", "Unknown member"),
                "email": member.get("email", ""),
                "student_id": member.get("student_id"),
            } if member else None
            results.append(reservation)
        return results

    def fulfill(self, reservation_id, staff_id):
        reservation = self.repository.find_reservation(reservation_id)
        if reservation is None:
            raise LookupError("Reservation not found.")
        if reservation.get("status") != "READY_FOR_PICKUP":
            raise ValueError("Only reservations ready for pickup can be fulfilled.")
        now = datetime.now(timezone.utc)
        hold_until = reservation.get("hold_until")
        if hold_until and hold_until.tzinfo is None:
            hold_until = hold_until.replace(tzinfo=timezone.utc)
        if hold_until and now > hold_until:
            expired = self.repository.expire_ready_reservation(reservation["_id"], now)
            if expired:
                self.repository.release_reserved_copy(reservation["copy_id"], now)
            raise ValueError("The pickup hold has expired. The reservation is now expired.")
        student = self.repository.find_active_student(str(reservation["user_id"]))
        if student is None:
            raise LookupError("The student account is no longer active.")
        if self.repository.count_active_loans(student["_id"]) >= 5:
            raise ValueError("This student has reached the maximum of five active loans.")
        staff_oid = self.repository.object_id(staff_id)
        if staff_oid is None:
            raise ValueError("Invalid staff account.")
        copy = self.repository.claim_reserved_copy_for_loan(reservation["copy_id"], now)
        if copy is None:
            raise ValueError("The reserved physical copy is no longer available for collection.")
        loan_document = {
            "copy_id": copy["_id"], "user_id": student["_id"], "issued_by": staff_oid,
            "borrowed_at": now,
            "due_at": now + timedelta(days=self.repository.loan_period_days()),
            "status": "ACTIVE", "created_at": now, "updated_at": now,
        }
        try:
            loan = self.repository.create_loan(loan_document)
            fulfilled = self.repository.mark_fulfilled(reservation["_id"], now)
            if fulfilled is None:
                self.repository.delete_loan(loan["_id"])
                self.repository.restore_copy_reserved(copy["_id"], now)
                raise ValueError("Reservation status changed. Refresh and try again.")
        except Exception:
            self.repository.restore_copy_reserved(copy["_id"], now)
            raise
        return {"reservation": serialize_reservation(fulfilled), "loan": serialize_loan(loan)}

    def allocate_next(self, book_id):
        book = self.repository.find_book(book_id)
        if book is None:
            raise LookupError("Book not found.")
        now = datetime.now(timezone.utc)
        for item in self.repository.list_book_reservations(book["_id"]):
            self._expire_if_due(item, now)
        waiting = self.repository.list_queue(book["_id"])
        if not waiting:
            raise LookupError("There are no waiting reservations for this book.")
        copy = self.repository.find_available_copy(book["_id"])
        if copy is None:
            raise ValueError("No available copy can be allocated right now.")

        now = datetime.now(timezone.utc)
        claimed = self.repository.claim_copy(copy["_id"], now)
        if claimed is None:
            raise ValueError("The available copy was just claimed. Refresh and try again.")
        ready = self.repository.mark_ready(
            waiting[0]["_id"], claimed["_id"], now,
            now + timedelta(days=self.HOLD_DAYS),
        )
        if ready is None:
            self.repository.release_reserved_copy(claimed["_id"], now)
            raise ValueError("The reservation queue changed. Refresh and try again.")
        return serialize_reservation(ready)
