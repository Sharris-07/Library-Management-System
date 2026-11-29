"""Fine and payment response serialization."""

def serialize_fine(document):
    if document is None:
        return None
    outstanding = max(
        0,
        document["assessed_amount_cents"]
        - document.get("amount_paid_cents", 0)
        - document.get("waived_amount_cents", 0),
    )
    return {
        "id": str(document["_id"]),
        "loan_id": str(document["loan_id"]),
        "user_id": str(document["user_id"]),
        "assessed_amount_cents": document["assessed_amount_cents"],
        "amount_paid_cents": document.get("amount_paid_cents", 0),
        "waived_amount_cents": document.get("waived_amount_cents", 0),
        "outstanding_amount_cents": outstanding,
        "currency": document.get("currency", "EUR"),
        "daily_rate_cents": document.get("daily_rate_cents", 0),
        "days_overdue": document.get("days_overdue", 0),
        "status": document["status"],
        "created_at": document["created_at"].isoformat(),
        "updated_at": document["updated_at"].isoformat(),
    }


def serialize_payment(document):
    if document is None:
        return None
    return {
        "id": str(document["_id"]),
        "fine_id": str(document["fine_id"]),
        "user_id": str(document["user_id"]),
        "received_by": str(document["received_by"]),
        "amount_cents": document["amount_cents"],
        "currency": document["currency"],
        "method": document["method"],
        "status": document["status"],
        "paid_at": document["paid_at"].isoformat(),
        "receipt_number": document.get("receipt_number"),
    }
