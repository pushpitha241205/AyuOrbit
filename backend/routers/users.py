from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.models.audit import AuditLog
from backend.models.user import User
from backend.schemas.auth import UserOut
from backend.services.auth_service import require_roles, serialize_user

router = APIRouter(prefix="/users", tags=["Users & RBAC"])


@router.get("", response_model=list[UserOut])
def list_users(
    role: str | None = Query(default=None),
    current_user: User = Depends(require_roles("super_admin", "home_admin")),
    db: Session = Depends(get_db),
):
    """List users (restricted to Super Admin and Old Age Home Admin)."""
    stmt = select(User).options(joinedload(User.role)).order_by(User.id.asc())
    users = db.scalars(stmt).all()
    if role:
        users = [u for u in users if u.role.name == role]
    return [serialize_user(u) for u in users]


@router.patch("/{user_id}/status", response_model=UserOut)
def set_user_active_status(
    user_id: int,
    is_active: bool,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    """Activate or deactivate an account (Super Admin only)."""
    if user_id == current_user.id and not is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Super Admin cannot deactivate their own active session.",
        )
    target = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    target.is_active = is_active
    db.commit()
    db.refresh(target)
    return serialize_user(target)


@router.get("/audit-logs")
def get_recent_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles("super_admin", "home_admin")),
    db: Session = Depends(get_db),
):
    """View recent security audit logs (admin only)."""
    logs = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
    return [
        {
            "id": entry.id,
            "user_id": entry.user_id,
            "action": entry.action,
            "resource_type": entry.resource_type,
            "resource_id": entry.resource_id,
            "ip_address": entry.ip_address,
            "details": entry.details_json,
            "created_at_utc": entry.created_at_utc.isoformat(),
        }
        for entry in logs
    ]
