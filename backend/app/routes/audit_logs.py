"""Staff-only audit log search endpoints."""
from flask import Blueprint, current_app, jsonify, request

from ..extensions import mongo
from ..repositories.activity_log_repository import ActivityLogRepository
from ..services.activity_log_service import ActivityLogService
from ..utils.auth import roles_required

audit_bp = Blueprint("audit", __name__)


def _service():
    return ActivityLogService(ActivityLogRepository(mongo.db))


@audit_bp.get("/audit-logs")
@roles_required("LIBRARIAN", "ADMIN")
def list_audit_logs():
    try:
        limit = int(request.args.get("limit", 50))
        logs = _service().search(
            action=request.args.get("action"),
            entity_type=request.args.get("entity_type"),
            actor_user_id=request.args.get("actor_user_id"),
            limit=limit,
        )
        return jsonify({"logs": logs, "limit": limit, "count": len(logs)}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Audit log query failed.")
        return jsonify({"error": "Audit logs could not be loaded."}), 500
