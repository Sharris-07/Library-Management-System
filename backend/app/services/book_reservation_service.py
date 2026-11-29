"""Business rules for student reservations and staff allocation."""
from datetime import datetime, timedelta, timezone

from pymongo.errors import DuplicateKeyError

from ..models.book_reservation import serialize_reservation


class BookReservationService:
    HOLD_DAYS = 3

    def __init__(self, repository):
        self.repository = repository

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
        reservation = self.repository.cancel(reservation_oid, user_oid, datetime.now(timezone.utc))
        if reservation is None:
            raise LookupError("Active reservation not found for this student.")
        if reservation.get("copy_id"):
            self.repository.release_reserved_copy(reservation["copy_id"], datetime.now(timezone.utc))
        return serialize_reservation(reservation)

    def queue(self, book_id):
        book = self.repository.find_book(book_id)
        if book is None:
            raise LookupError("Book not found.")
        results = []
        for item in self.repository.list_queue(book["_id"]):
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

    def allocate_next(self, book_id):
        book = self.repository.find_book(book_id)
        if book is None:
            raise LookupError("Book not found.")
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
