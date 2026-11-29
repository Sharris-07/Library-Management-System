"""Loan response serialization."""


def serialize_loan(document):
    if document is None:
        return None
    return {
        "id": str(document["_id"]),
        "copy_id": str(document["copy_id"]),
        "user_id": str(document["user_id"]),
        "issued_by": str(document["issued_by"]),
        "borrowed_at": document["borrowed_at"].isoformat(),
        "due_at": document["due_at"].isoformat(),
        "returned_at": document["returned_at"].isoformat() if document.get("returned_at") else None,
        "received_by": str(document["received_by"]) if document.get("received_by") else None,
        "status": document["status"],
    }
