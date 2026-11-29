"""Serializers for library entry slots and bookings."""


def serialize_slot(document):
    if document is None:
        return None
    return {
        "id": str(document["_id"]),
        "library_id": str(document["library_id"]),
        "starts_at": document["starts_at"].isoformat(),
        "ends_at": document["ends_at"].isoformat(),
        "capacity": document["capacity"],
        "booked_count": document["booked_count"],
        "available_places": max(0, document["capacity"] - document["booked_count"]),
        "status": document["status"],
    }


def serialize_booking(document):
    if document is None:
        return None
    result = {
        "id": str(document["_id"]),
        "slot_id": str(document["slot_id"]),
        "library_id": str(document["library_id"]),
        "user_id": str(document["user_id"]),
        "status": document["status"],
        "booked_at": document["booked_at"].isoformat(),
    }
    for field in ("checked_in_at", "cancelled_at", "cancellation_reason"):
        if document.get(field) is not None:
            value = document[field]
            result[field] = value.isoformat() if hasattr(value, "isoformat") else value
    return result
