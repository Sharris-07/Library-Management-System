"""Persistence operations for audit events."""
from pymongo import DESCENDING


class ActivityLogRepository:
    def __init__(self, database):
        self.logs = database["activity_logs"]

    def create(self, document):
        result = self.logs.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def search(self, filters, limit):
        cursor = self.logs.find(filters).sort("occurred_at", DESCENDING)
        return list(cursor)[:limit]
