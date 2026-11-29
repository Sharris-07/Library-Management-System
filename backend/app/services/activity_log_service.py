"""Audit trail query and serialization rules."""
from bson import ObjectId
from bson.errors import InvalidId

from ..repositories.activity_log_repository import ActivityLogRepository


class ActivityLogService:
    def __init__(self, repository: ActivityLogRepository):
        self.repository = repository

    @staticmethod
    def _serialize(document):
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

    def search(self, action=None, entity_type=None, actor_user_id=None, limit=50):
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100.")
        filters = {}
        if action:
            filters["action"] = action.strip()
        if entity_type:
            filters["entity_type"] = entity_type.strip().upper()
        if actor_user_id:
            try:
                filters["actor_user_id"] = ObjectId(actor_user_id)
            except (InvalidId, TypeError) as exc:
                raise ValueError("actor_user_id must be a valid user ID.") from exc
        return [self._serialize(item) for item in self.repository.search(filters, limit)]
