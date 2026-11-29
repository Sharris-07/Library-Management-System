"""Book reservation response serialization."""

def serialize_reservation(document):
    if document is None:
        return None
    return {
        "id": str(document["_id"]),
        "book_id": str(document["book_id"]),
        "user_id": str(document["user_id"]),
        "status": document["status"],
        "requested_at": document["requested_at"].isoformat(),
        "copy_id": str(document["copy_id"]) if document.get("copy_id") else None,
        "allocated_at": document["allocated_at"].isoformat() if document.get("allocated_at") else None,
        "hold_until": document["hold_until"].isoformat() if document.get("hold_until") else None,
        "fulfilled_at": document["fulfilled_at"].isoformat() if document.get("fulfilled_at") else None,
        "cancelled_at": document["cancelled_at"].isoformat() if document.get("cancelled_at") else None,
    }
