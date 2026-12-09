from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models.care_network import (
    CaregiverAssignment,
    ConsentRecord,
    Doctor,
    ElderlyProfile,
    Facility,
    FamilyAccessPermission,
    FamilyMember,
)
from backend.models.clinical import Appointment
from backend.models.user import User


def get_elderly_or_404(db: Session, elderly_id: int) -> ElderlyProfile:
    profile = db.scalar(select(ElderlyProfile).where(ElderlyProfile.id == elderly_id))
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Elderly profile not found.")
    return profile


def get_accessible_elderly_ids(db: Session, user: User) -> list[int]:
    """Return list of elderly_profile IDs the user is authorized to access."""
    role = user.role.name
    if role == "super_admin":
        return list(db.scalars(select(ElderlyProfile.id)).all())

    if role == "home_admin":
        fac_ids = list(
            db.scalars(select(Facility.id).where(Facility.admin_user_id == user.id)).all()
        )
        if not fac_ids:
            return []
        return list(
            db.scalars(select(ElderlyProfile.id).where(ElderlyProfile.facility_id.in_(fac_ids))).all()
        )

    if role == "elderly":
        return list(
            db.scalars(select(ElderlyProfile.id).where(ElderlyProfile.user_id == user.id)).all()
        )

    if role in ("family", "guardian"):
        return list(
            db.scalars(
                select(FamilyAccessPermission.elderly_id)
                .join(FamilyMember, FamilyMember.id == FamilyAccessPermission.family_member_id)
                .where(
                    FamilyMember.user_id == user.id,
                    FamilyAccessPermission.revoked_at.is_(None),
                )
            ).all()
        )

    if role == "caregiver":
        return list(
            db.scalars(
                select(CaregiverAssignment.elderly_id).where(
                    CaregiverAssignment.caregiver_user_id == user.id,
                    CaregiverAssignment.is_active.is_(True),
                )
            ).all()
        )

    if role == "doctor":
        doc = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
        if not doc:
            return []
        primary_ids = set(
            db.scalars(
                select(ElderlyProfile.id).where(ElderlyProfile.primary_doctor_id == doc.id)
            ).all()
        )
        appt_ids = set(
            db.scalars(select(Appointment.elderly_id).where(Appointment.doctor_id == doc.id)).all()
        )
        consent_ids = set(
            db.scalars(
                select(ConsentRecord.elderly_id).where(
                    ConsentRecord.granted_to_user_id == user.id,
                    ConsentRecord.is_granted.is_(True),
                    ConsentRecord.revoked_at_utc.is_(None),
                )
            ).all()
        )
        return sorted(primary_ids | appt_ids | consent_ids)

    return []


def verify_elderly_access(
    db: Session,
    user: User,
    elderly_id: int,
    *,
    permission_flag: Optional[str] = None,
    require_write: bool = False,
) -> ElderlyProfile:
    """Enforce object-level authorization and family permission granularity."""
    profile = get_elderly_or_404(db, elderly_id)
    role = user.role.name

    if role == "super_admin":
        return profile

    if role == "home_admin":
        if profile.facility_id:
            fac = db.scalar(select(Facility).where(Facility.id == profile.facility_id))
            if fac and fac.admin_user_id == user.id:
                return profile
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Facility administrator does not manage this elderly profile.",
        )

    if role == "elderly":
        if profile.user_id == user.id:
            return profile
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this profile.")

    if role in ("family", "guardian"):
        fm = db.scalar(
            select(FamilyMember).where(
                FamilyMember.user_id == user.id,
                FamilyMember.elderly_id == elderly_id,
            )
        )
        if not fm:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not linked to this elderly profile.")
        perm = db.scalar(
            select(FamilyAccessPermission).where(
                FamilyAccessPermission.family_member_id == fm.id,
                FamilyAccessPermission.elderly_id == elderly_id,
                FamilyAccessPermission.revoked_at.is_(None),
            )
        )
        if not perm:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Family access permissions revoked or missing.")
        if permission_flag and not getattr(perm, permission_flag, False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing family permission: {permission_flag}.",
            )
        return profile

    if role == "caregiver":
        assignment = db.scalar(
            select(CaregiverAssignment).where(
                CaregiverAssignment.caregiver_user_id == user.id,
                CaregiverAssignment.elderly_id == elderly_id,
                CaregiverAssignment.is_active.is_(True),
            )
        )
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Caregiver is not assigned to this elderly profile.",
            )
        return profile

    if role == "doctor":
        if elderly_id in get_accessible_elderly_ids(db, user):
            return profile
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Doctor is not authorized for this patient.")

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized role.")
