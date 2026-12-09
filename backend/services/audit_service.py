from typing import Any, Optional

from fastapi import Request
from sqlalchemy.orm import Session

from backend.models.audit import AuditLog


def log_audit_event(
    db: Session,
    *,
    action: str,
    resource_type: str,
    user_id: Optional[int] = None,
    resource_id: Optional[str] = None,
    request: Optional[Request] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    """Persist an immutable audit trail entry for security-relevant events."""
    ip_address = None
    user_agent = None
    if request is not None:
        ip_address = request.client.host if request.client else None
        user_agent = (request.headers.get("user-agent") or "")[:255] or None

    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        ip_address=ip_address,
        user_agent=user_agent,
        details_json=details,
    )
    db.add(entry)
    db.flush()
    return entry
