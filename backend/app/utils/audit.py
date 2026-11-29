"""Safe audit-event recording helpers for successful API mutations."""
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from flask import current_app, g, request, session

from ..extensions import mongo
from ..repositories.activity_log_repository import ActivityLogRepository


ACTION_NAMES = {
    "auth.register": "USER_REGISTERED",
    "auth.login": "USER_LOGGED_IN",
    "auth.logout": "USER_LOGGED_OUT",
    "users.create_staff": "STAFF_ACCOUNT_CREATED",
    "users.update_user_status": "USER_ACCOUNT_STATUS_CHANGED",
    "users.reset_user_password": "USER_PASSWORD_RESET",
    "system_settings.update_settings": "SYSTEM_SETTINGS_UPDATED",
    "catalogue.create_book": "BOOK_CREATED",
    "catalogue.update_book": "BOOK_UPDATED",
    "catalogue.add_copy": "BOOK_COPY_CREATED",
    "entry_booking.create_entry_slot": "ENTRY_SLOT_CREATED",
    "entry_booking.change_entry_slot_status": "ENTRY_SLOT_STATUS_CHANGED",
    "entry_booking.book_entry_slot": "ENTRY_BOOKING_CREATED",
    "entry_booking.cancel_entry_booking": "ENTRY_BOOKING_CANCELLED",
    "entry_booking.check_in_booking": "ENTRY_BOOKING_CHECKED_IN",
    "entry_booking.mark_no_show": "ENTRY_BOOKING_NO_SHOW",
    "loans.issue_loan": "BOOK_ISSUED",
    "loans.return_loan": "BOOK_RETURNED",
    "book_reservations.reserve_book": "BOOK_RESERVED",
    "book_reservations.cancel_reservation": "BOOK_RESERVATION_CANCELLED",
    "book_reservations.allocate_next_reservation": "RESERVATION_COPY_ALLOCATED",
    "book_reservations.fulfill_reservation": "RESERVATION_FULFILLED",
    "fines.assess_fine": "FINE_ASSESSED",
    "fines.record_payment": "FINE_PAYMENT_RECORDED",
    "fines.waive_fine": "FINE_WAIVED",
}


def _as_object_id(value):
    if not value:
        return None
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def capture_actor_before_request():
    """Preserve the authenticated actor for logout, which clears the session."""
    g.audit_actor_user_id = session.get("user_id")


def record_successful_mutation(response):
    """Record successful state-changing API calls without storing request bodies."""
    if not request.path.startswith("/api/") or request.method not in {"POST", "PATCH", "PUT", "DELETE"}:
        return response
    failed_login = request.endpoint == "auth.login" and response.status_code == 401
    if (response.status_code >= 400 and not failed_login) or not request.endpoint:
        return response

    action = "USER_LOGIN_FAILED" if failed_login else ACTION_NAMES.get(request.endpoint)
    if not action:
        return response

    try:
        actor_id = _as_object_id(session.get("user_id") or getattr(g, "audit_actor_user_id", None))
        payload = response.get_json(silent=True) or {}
        if actor_id is None and request.endpoint == "auth.register":
            actor_id = _as_object_id((payload.get("user") or {}).get("id"))
        entity_key = next(
            (key for key in ("book", "copy", "slot", "booking", "loan", "reservation", "fine", "payment", "user")
             if isinstance(payload.get(key), dict) and payload[key].get("id")),
            None,
        )
        route_values = request.view_args or {}
        entity_id_value = next(
            (route_values[key] for key in (
                "book_id", "copy_id", "slot_id", "booking_id", "loan_id",
                "reservation_id", "fine_id",
            ) if route_values.get(key)),
            None,
        )
        if entity_id_value is None and entity_key:
            entity_id_value = payload[entity_key]["id"]
        if entity_id_value is None and actor_id is not None:
            entity_id_value = str(actor_id)
        if entity_id_value is None:
            entity_id_value = request.endpoint

        entity_type = {
            "USER_REGISTERED": "USER", "USER_LOGGED_IN": "USER", "USER_LOGGED_OUT": "USER", "USER_LOGIN_FAILED": "USER", "STAFF_ACCOUNT_CREATED": "USER", "USER_ACCOUNT_STATUS_CHANGED": "USER", "USER_PASSWORD_RESET": "USER", "SYSTEM_SETTINGS_UPDATED": "SYSTEM_SETTING",
            "BOOK_CREATED": "BOOK", "BOOK_UPDATED": "BOOK", "BOOK_COPY_CREATED": "BOOK_COPY",
            "ENTRY_SLOT_CREATED": "ENTRY_SLOT", "ENTRY_SLOT_STATUS_CHANGED": "ENTRY_SLOT",
            "ENTRY_BOOKING_CREATED": "BOOKING", "ENTRY_BOOKING_CANCELLED": "BOOKING",
            "ENTRY_BOOKING_CHECKED_IN": "BOOKING", "ENTRY_BOOKING_NO_SHOW": "BOOKING",
            "BOOK_ISSUED": "LOAN", "BOOK_RETURNED": "LOAN",
            "BOOK_RESERVED": "BOOK_RESERVATION", "BOOK_RESERVATION_CANCELLED": "BOOK_RESERVATION",
            "RESERVATION_COPY_ALLOCATED": "BOOK_RESERVATION", "RESERVATION_FULFILLED": "BOOK_RESERVATION",
            "FINE_ASSESSED": "FINE", "FINE_PAYMENT_RECORDED": "PAYMENT", "FINE_WAIVED": "FINE",
        }[action]

        if mongo.db is None:
            return response

        ActivityLogRepository(mongo.db).create({
            "actor_user_id": actor_id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": _as_object_id(entity_id_value) or str(entity_id_value),
            "occurred_at": datetime.now(timezone.utc),
            "details": {
                "endpoint": request.endpoint,
                "http_method": request.method,
                "response_status": response.status_code,
            },
        })
    except Exception:
        current_app.logger.exception("Audit event could not be recorded.")
    return response
