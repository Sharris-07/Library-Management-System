"""Staff-only audit log search endpoints."""
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, current_app, jsonify, request

from ..extensions import mongo
from ..utils.auth import roles_required

audit_bp = Blueprint("audit", __name__)


def _serialize_log(document):
    occurred_at = document.get("occurred_at")
    return {
        "id": str(document.get("_id", "")),
        "actor_user_id": str(document["actor_user_id"]) if document.get("actor_user_id") else None,
        "action": document["action"],
        "entity_type": document["entity_type"],
        "entity_id": str(document["entity_id"]),
        "occurred_at": occurred_at.isoformat() if occurred_at else None,
        "details": document.get("details", {}),
    }


@audit_bp.get("/audit-logs")
@roles_required("LIBRARIAN", "ADMIN")
def list_audit_logs():
    try:
        limit = int(request.args.get("limit", 50))
        if not 1 <= limit <= 100:
            return jsonify({"error": "Limit must be between 1 and 100."}), 400

        query = {}
        action = request.args.get("action", "").strip()
        entity_type = request.args.get("entity_type", "").strip().upper()
        actor_id = request.args.get("actor_user_id", "").strip()
        if action:
            query["action"] = action
        if entity_type:
            query["entity_type"] = entity_type
        if actor_id:
            try:
                query["actor_user_id"] = ObjectId(actor_id)
            except (InvalidId, TypeError):
                return jsonify({"error": "actor_user_id must be a valid user ID."}), 400

        cursor = mongo.db["activity_logs"].find(query).sort("occurred_at", -1)
        logs = [_serialize_log(item) for item in list(cursor)[:limit]]
        return jsonify({"logs": logs, "limit": limit, "count": len(logs)}), 200
    except Exception:
        current_app.logger.exception("Audit log query failed.")
        return jsonify({"error": "Audit logs could not be loaded."}), 500
