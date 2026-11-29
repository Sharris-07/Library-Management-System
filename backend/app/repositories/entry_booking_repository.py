"""MongoDB data access for library entry slots and bookings."""
from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, DESCENDING, ReturnDocument


class EntryBookingRepository:
    def __init__(self, database):
        self.slots = database["entry_slots"]
        self.bookings = database["bookings"]
        self.locations = database["library_locations"]
        self.users = database["users"]

    @staticmethod
    def object_id(value):
        try:
            return ObjectId(value)
        except (InvalidId, TypeError):
            return None

    def find_active_location(self, location_id):
        oid = self.object_id(location_id)
        if oid is None:
            return None
        return self.locations.find_one({"_id": oid, "is_active": True})

    def create_slot(self, document):
        result = self.slots.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def find_slot(self, slot_id):
        oid = self.object_id(slot_id)
        return self.slots.find_one({"_id": oid}) if oid else None

    def list_staff_slots(self):
        """Return entry slots for the staff attendance desk."""
        return list(self.slots.find({}).sort("starts_at", DESCENDING).limit(200))

    def list_slot_bookings(self, slot_id):
        oid = self.object_id(slot_id)
        if oid is None:
            return []
        return list(self.bookings.find({"slot_id": oid}).sort("booked_at", ASCENDING))

    def find_user(self, user_id):
        oid = self.object_id(user_id)
        return self.users.find_one({"_id": oid}) if oid else None

    def list_open_slots(self, now):
        return list(self.slots.find({
            "status": "OPEN",
            "starts_at": {"$gt": now},
        }).sort("starts_at", ASCENDING))

    def set_slot_status(self, slot_id, status, now):
        oid = self.object_id(slot_id)
        if oid is None:
            return None
        return self.slots.find_one_and_update(
            {"_id": oid, "starts_at": {"$gt": now}},
            {"$set": {"status": status, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    def reserve_capacity(self, slot_id, now):
        oid = self.object_id(slot_id)
        if oid is None:
            return None
        # The capacity predicate and increment execute as one MongoDB operation.
        return self.slots.find_one_and_update(
            {
                "_id": oid,
                "status": "OPEN",
                "starts_at": {"$gt": now},
                "$expr": {"$lt": ["$booked_count", "$capacity"]},
            },
            {"$inc": {"booked_count": 1}, "$set": {"updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    def release_capacity(self, slot_id, now):
        oid = self.object_id(slot_id)
        if oid is not None:
            self.slots.update_one(
                {"_id": oid, "booked_count": {"$gt": 0}},
                {"$inc": {"booked_count": -1}, "$set": {"updated_at": now}},
            )

    def create_booking(self, document):
        result = self.bookings.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def find_booking(self, booking_id):
        oid = self.object_id(booking_id)
        return self.bookings.find_one({"_id": oid}) if oid else None

    def find_confirmed_booking(self, slot_id, user_id):
        return self.bookings.find_one({
            "slot_id": slot_id, "user_id": user_id, "status": "CONFIRMED"
        })

    def list_user_bookings(self, user_id):
        return list(self.bookings.find({"user_id": user_id}).sort("booked_at", DESCENDING))

    def update_booking(self, booking_id, expected_status, updates):
        oid = self.object_id(booking_id)
        if oid is None:
            return None
        return self.bookings.find_one_and_update(
            {"_id": oid, "status": expected_status},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    def find_one_booking_for_slot(self, booking_id, user_id):
        oid = self.object_id(booking_id)
        if oid is None:
            return None
        return self.bookings.find_one({"_id": oid, "user_id": user_id})
