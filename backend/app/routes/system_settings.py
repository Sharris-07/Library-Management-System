"""Administrator-only system policy settings."""
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, jsonify, request

from ..extensions import mongo
from ..utils.auth import get_authenticated_user, roles_required

settings_bp = Blueprint("system_settings", __name__)

DEFAULTS = {
    "loan_period_days": 14,
    "fine_daily_rate_cents": 50,
}


def _read_settings():
    result = dict(DEFAULTS)
    for key in DEFAULTS:
        record = mongo.db["system_settings"].find_one({"key": key})
        if record is not None:
            result[key] = record.get("value", DEFAULTS[key])
    return result


@settings_bp.get("/system-settings")
@roles_required("ADMIN")
def get_settings():
    try:
        return jsonify({"settings": _read_settings()}), 200
    except Exception:
        current_app.logger.exception("System settings could not be loaded.")
        return jsonify({"error": "System settings could not be loaded."}), 500


@settings_bp.put("/system-settings")
@roles_required("ADMIN")
def update_settings():
    data = request.get_json(silent=True) or {}
    loan_days = data.get("loan_period_days")
    fine_rate = data.get("fine_daily_rate_cents")

    if not isinstance(loan_days, int) or isinstance(loan_days, bool) or not 1 <= loan_days <= 90:
        return jsonify({"error": "Loan period must be a whole number between 1 and 90 days."}), 400
    if not isinstance(fine_rate, int) or isinstance(fine_rate, bool) or not 0 <= fine_rate <= 10000:
        return jsonify({"error": "Daily fine rate must be a whole number of cents between 0 and 10000."}), 400

    try:
        actor = get_authenticated_user()
        now = datetime.now(timezone.utc)
        values = {
            "loan_period_days": loan_days,
            "fine_daily_rate_cents": fine_rate,
        }
        for key, value in values.items():
            mongo.db["system_settings"].update_one(
                {"key": key},
                {
                    "$set": {"value": value, "updated_by": ObjectId(actor.id), "updated_at": now},
                    "$inc": {"version": 1},
                },
                upsert=True,
            )
        return jsonify({"message": "System settings saved.", "settings": _read_settings()}), 200
    except Exception:
        current_app.logger.exception("System settings update failed.")
        return jsonify({"error": "System settings could not be saved."}), 500
