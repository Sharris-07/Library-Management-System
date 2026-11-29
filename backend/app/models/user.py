"""User domain model for authentication and authorization."""
from dataclasses import dataclass
from datetime import datetime
from bson import ObjectId


@dataclass
class User:
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    student_id: str | None = None

    @classmethod
    def from_document(cls, document):
        return cls(
            id=str(document["_id"]),
            email=document["email"],
            full_name=document["full_name"],
            role=document["role"],
            is_active=document["is_active"],
            created_at=document["created_at"],
            updated_at=document["updated_at"],
            student_id=document.get("student_id"),
        )

    def to_public_dict(self):
        """Return safe user data. Password hashes are never exposed."""
        return {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "student_id": self.student_id,
            "is_active": self.is_active,
        }


def new_user_document(email, password_hash, full_name, now):
    """Build the MongoDB document for a newly registered student."""
    return {
        "_id": ObjectId(),
        "email": email,
        "password_hash": password_hash,
        "full_name": full_name,
        "role": "STUDENT",
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
