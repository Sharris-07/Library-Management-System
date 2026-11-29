"""Business rules for library entry slot booking and attendance."""
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from ..models.entry_booking import serialize_booking, serialize_slot


class EntryBookingService:
    def __init__(self, repository):
        self.repository = repository

    @staticmethod
    def _parse_datetime(value, field):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} is required.")
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"{field} must be a valid ISO-8601 date/time.") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError(f"{field} must include a timezone.")
        return parsed.astimezone(timezone.utc)

    def staff_slots(self):
        return [serialize_slot(slot) for slot in self.repository.list_staff_slots()]

    def slot_bookings(self, slot_id):
        slot = self.repository.find_slot(slot_id)
        if slot is None:
            raise LookupError("Entry slot not found.")
        bookings = []
        for booking in self.repository.list_slot_bookings(slot_id):
            member = self.repository.find_user(str(booking["user_id"]))
            item = serialize_booking(booking)
            item["member"] = {
                "id": str(member["_id"]),
                "full_name": member.get("full_name", "Unknown member"),
                "email": member.get("email", ""),
                "student_id": member.get("student_id"),
            } if member else None
            bookings.append(item)
        return {"slot": serialize_slot(slot), "bookings": bookings}

    def list_open_slots(self):
        now = datetime.now(timezone.utc)
        return [serialize_slot(slot) for slot in self.repository.list_open_slots(now)]

    def create_slot(self, data):
        library_id = data.get("library_id")
        location = self.repository.find_active_location(library_id)
        if location is None:
            raise ValueError("A valid active library location is required.")
        starts_at = self._parse_datetime(data.get("starts_at"), "Start time")
        ends_at = self._parse_datetime(data.get("ends_at"), "End time")
        now = datetime.now(timezone.utc)
        if starts_at <= now:
            raise ValueError("Entry slots must start in the future.")
        if ends_at <= starts_at:
            raise ValueError("End time must be later than start time.")
        try:
            capacity = int(data.get("capacity"))
        except (TypeError, ValueError):
            raise ValueError("Capacity must be a positive whole number.")
        if capacity < 1:
            raise ValueError("Capacity must be a positive whole number.")
        document = {
            "library_id": location["_id"],
            "starts_at": starts_at,
            "ends_at": ends_at,
            "capacity": capacity,
            "booked_count": 0,
            "status": "OPEN",
            "created_at": now,
            "updated_at": now,
        }
        try:
            return serialize_slot(self.repository.create_slot(document))
        except DuplicateKeyError as exc:
            raise ValueError("A slot already exists for this library and start time.") from exc

    def change_slot_status(self, slot_id, status):
        if status not in ("OPEN", "CLOSED", "CANCELLED"):
            raise ValueError("Status must be OPEN, CLOSED, or CANCELLED.")
        now = datetime.now(timezone.utc)
        slot = self.repository.find_slot(slot_id)
        if slot is None:
            raise LookupError("Entry slot not found.")
        if slot["starts_at"] <= now:
            raise ValueError("A slot cannot be changed after it has started.")
        if status == "OPEN" and slot["booked_count"] >= slot["capacity"]:
            raise ValueError("A full slot cannot be reopened.")
        updated = self.repository.set_slot_status(slot_id, status, now)
        if updated is None:
            raise ValueError("The slot has already started and cannot be changed.")
        return serialize_slot(updated)

    def book_slot(self, slot_id, user_id):
        now = datetime.now(timezone.utc)
        slot = self.repository.reserve_capacity(slot_id, now)
        if slot is None:
            existing = self.repository.find_slot(slot_id)
            if existing is None:
                raise LookupError("Entry slot not found.")
            if existing["status"] != "OPEN" or existing["starts_at"] <= now:
                raise ValueError("This entry slot is not open for booking.")
            raise ValueError("This entry slot is fully booked.")
        document = {
            "slot_id": slot["_id"],
            "library_id": slot["library_id"],
            "user_id": self.repository.object_id(user_id),
            "status": "CONFIRMED",
            "booked_at": now,
            "created_at": now,
            "updated_at": now,
        }
        if document["user_id"] is None:
            self.repository.release_capacity(slot["_id"], now)
            raise ValueError("Invalid user account.")
        try:
            return serialize_booking(self.repository.create_booking(document))
        except DuplicateKeyError as exc:
            self.repository.release_capacity(slot["_id"], now)
            raise ValueError("You already have an active booking for this slot.") from exc
        except Exception:
            self.repository.release_capacity(slot["_id"], now)
            raise

    def my_bookings(self, user_id):
        user_oid = self.repository.object_id(user_id)
        if user_oid is None:
            return []
        results = []
        for item in self.repository.list_user_bookings(user_oid):
            booking = serialize_booking(item)
            slot = self.repository.find_slot(booking["slot_id"])
            booking["slot"] = {
                "starts_at": slot["starts_at"].isoformat(),
                "ends_at": slot["ends_at"].isoformat(),
            } if slot else None
            results.append(booking)
        return results

    def cancel_booking(self, booking_id, user_id):
        user_oid = self.repository.object_id(user_id)
        booking = self.repository.find_one_booking_for_slot(booking_id, user_oid)
        if booking is None:
            raise LookupError("Booking not found.")
        if booking["status"] != "CONFIRMED":
            raise ValueError("Only confirmed bookings can be cancelled.")
        slot = self.repository.find_slot(str(booking["slot_id"]))
        now = datetime.now(timezone.utc)
        if slot is None or slot["starts_at"] <= now:
            raise ValueError("A booking cannot be cancelled after its slot has started.")
        updated = self.repository.update_booking(booking_id, "CONFIRMED", {
            "status": "CANCELLED", "cancelled_at": now, "updated_at": now,
        })
        if updated is None:
            raise ValueError("Booking status changed. Refresh and try again.")
        self.repository.release_capacity(booking["slot_id"], now)
        return serialize_booking(updated)

    def record_attendance(self, booking_id, staff_id, status):
        if status not in ("CHECKED_IN", "NO_SHOW"):
            raise ValueError("Attendance status is invalid.")
        booking = self.repository.find_booking(booking_id)
        if booking is None:
            raise LookupError("Booking not found.")
        if booking["status"] != "CONFIRMED":
            raise ValueError("Only confirmed bookings can be marked for attendance.")
        slot = self.repository.find_slot(str(booking["slot_id"]))
        now = datetime.now(timezone.utc)
        if slot is None:
            raise LookupError("Entry slot not found.")
        if status == "CHECKED_IN" and not (slot["starts_at"] <= now <= slot["ends_at"]):
            raise ValueError("Check-in is only allowed during the entry slot.")
        if status == "NO_SHOW" and now < slot["ends_at"]:
            raise ValueError("A no-show can only be recorded after the slot ends.")
        updates = {"status": status, "updated_at": now}
        if status == "CHECKED_IN":
            updates.update({"checked_in_at": now, "checked_in_by": self.repository.object_id(staff_id)})
        updated = self.repository.update_booking(booking_id, "CONFIRMED", updates)
        if updated is None:
            raise ValueError("Booking status changed. Refresh and try again.")
        # Attendance outcomes do not release capacity; the slot has started/ended.
        return serialize_booking(updated)
