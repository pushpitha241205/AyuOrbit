from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db, utcnow
from backend.models.care_network import (
    CaregiverAssignment,
    ConsentRecord,
    Doctor,
    ElderlyProfile,
    Facility,
    FamilyAccessPermission,
    FamilyMember,
    Room,
)
from backend.models.user import User
from backend.schemas.care_network import (
    CaregiverAssignOut,
    CaregiverAssignRequest,
    ConsentCreate,
    ConsentOut,
    DoctorCreate,
    DoctorOut,
    ElderlyProfileCreate,
    ElderlyProfileOut,
    ElderlyProfileUpdate,
    FacilityCreate,
    FacilityOut,
    FamilyLinkRequest,
    FamilyPermissionOut,
    RoomCreate,
    RoomOut,
)
from backend.services.access_service import get_accessible_elderly_ids, verify_elderly_access
from backend.services.audit_service import log_audit_event
from backend.services.auth_service import get_current_user, require_roles

router = APIRouter(tags=["Care Network & Profiles"])


# --- Facilities & Rooms ---

@router.post("/facilities", response_model=FacilityOut, status_code=status.HTTP_201_CREATED)
def create_facility(
    payload: FacilityCreate,
    current_user: User = Depends(require_roles("super_admin", "home_admin")),
    db: Session = Depends(get_db),
):
    admin_id = payload.admin_user_id
    if current_user.role.name == "home_admin":
        admin_id = current_user.id

    fac = Facility(
        name=payload.name,
        registration_number=payload.registration_number,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        country_code=payload.country_code.upper(),
        timezone=payload.timezone,
        phone=payload.phone,
        email=payload.email,
        admin_user_id=admin_id,
    )
    db.add(fac)
    db.commit()
    db.refresh(fac)
    return fac


@router.get("/facilities", response_model=list[FacilityOut])
def list_facilities(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Facility).order_by(Facility.id.asc())
    if current_user.role.name == "home_admin":
        stmt = stmt.where(Facility.admin_user_id == current_user.id)
    return list(db.scalars(stmt).all())


@router.post("/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    current_user: User = Depends(require_roles("super_admin", "home_admin")),
    db: Session = Depends(get_db),
):
    fac = db.scalar(select(Facility).where(Facility.id == payload.facility_id))
    if not fac:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Facility not found.")
    if current_user.role.name == "home_admin" and fac.admin_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not facility admin.")

    room = Room(**payload.model_dump())
    db.add(room)
    db.commit()
    db.refresh(room)
    return room


@router.get("/facilities/{facility_id}/rooms", response_model=list[RoomOut])
def list_facility_rooms(
    facility_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list(db.scalars(select(Room).where(Room.facility_id == facility_id)).all())


# --- Doctors ---

@router.post("/doctors", response_model=DoctorOut, status_code=status.HTTP_201_CREATED)
def create_doctor(
    payload: DoctorCreate,
    current_user: User = Depends(require_roles("super_admin", "home_admin", "doctor", "family", "guardian")),
    db: Session = Depends(get_db),
):
    user_id = payload.user_id
    if current_user.role.name == "doctor" and user_id is None:
        user_id = current_user.id
    doc = Doctor(
        user_id=user_id,
        full_name=payload.full_name,
        specialization=payload.specialization,
        hospital_name=payload.hospital_name,
        license_number=payload.license_number,
        phone=payload.phone,
        email=payload.email,
        country_code=payload.country_code.upper(),
        timezone=payload.timezone,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/doctors", response_model=list[DoctorOut])
def list_doctors(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list(db.scalars(select(Doctor).order_by(Doctor.id.asc())).all())


# --- Elderly Profiles & Multi-Profile Family Support ---

@router.post("/elderly-profiles", response_model=ElderlyProfileOut, status_code=status.HTTP_201_CREATED)
def create_elderly_profile(
    payload: ElderlyProfileCreate,
    request: Request,
    current_user: User = Depends(
        require_roles("super_admin", "home_admin", "elderly", "family", "guardian")
    ),
    db: Session = Depends(get_db),
):
    role = current_user.role.name
    elderly_user_id = payload.user_id
    if role == "elderly":
        elderly_user_id = current_user.id
    elif elderly_user_id is None and payload.elderly_user_email:
        matched_elder = db.scalar(
            select(User).where(User.email == payload.elderly_user_email.strip().lower())
        )
        if not matched_elder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No registered user found with email {payload.elderly_user_email}.",
            )
        elderly_user_id = matched_elder.id

    if role == "home_admin" and payload.facility_id:
        fac = db.scalar(select(Facility).where(Facility.id == payload.facility_id))
        if not fac or fac.admin_user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid facility ownership.")

    profile = ElderlyProfile(
        user_id=elderly_user_id,
        facility_id=payload.facility_id,
        room_id=payload.room_id,
        primary_doctor_id=payload.primary_doctor_id,
        full_name=payload.full_name,
        date_of_birth=payload.date_of_birth,
        age=payload.age,
        gender=payload.gender,
        profile_photo_url=payload.profile_photo_url,
        blood_group=payload.blood_group,
        address=payload.address,
        city=payload.city,
        country_code=payload.country_code.upper(),
        timezone=payload.timezone,
        preferred_language=payload.preferred_language,
        contact_phone=payload.contact_phone,
        allergies=payload.allergies,
        medical_conditions=payload.medical_conditions,
        medical_history=payload.medical_history,
        living_situation=payload.living_situation,
    )
    db.add(profile)
    db.flush()

    if payload.room_id:
        room = db.scalar(select(Room).where(Room.id == payload.room_id))
        if room:
            room.is_occupied = True

    # Automatically link family/guardian creator with full permissions + consent record
    if role in ("family", "guardian"):
        fm = FamilyMember(
            user_id=current_user.id,
            elderly_id=profile.id,
            relationship_type=payload.relationship_to_creator or "family",
            is_primary_contact=True,
            is_guardian=(role == "guardian"),
        )
        db.add(fm)
        db.flush()
        perm = FamilyAccessPermission(
            family_member_id=fm.id,
            elderly_id=profile.id,
            can_view_medications=True,
            can_manage_medications=True,
            can_view_medical_records=True,
            can_upload_medical_records=True,
            can_view_vitals=True,
            can_receive_sos=True,
            can_manage_appointments=True,
            granted_by_user_id=current_user.id,
        )
        db.add(perm)
        db.add(
            ConsentRecord(
                elderly_id=profile.id,
                granted_to_user_id=current_user.id,
                consent_type="full_family_care_coordination",
                granted_by_user_id=current_user.id,
                is_granted=True,
            )
        )

    log_audit_event(
        db,
        action="elderly_profile.create",
        resource_type="elderly_profile",
        user_id=current_user.id,
        resource_id=str(profile.id),
        request=request,
        details={"full_name": profile.full_name, "timezone": profile.timezone},
    )
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/elderly-profiles", response_model=list[ElderlyProfileOut])
def list_my_elderly_profiles(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ids = get_accessible_elderly_ids(db, current_user)
    if not ids:
        return []
    return list(
        db.scalars(
            select(ElderlyProfile)
            .where(ElderlyProfile.id.in_(ids))
            .order_by(ElderlyProfile.id.asc())
        ).all()
    )


@router.get("/elderly-profiles/{elderly_id}", response_model=ElderlyProfileOut)
def get_elderly_profile(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return verify_elderly_access(db, current_user, elderly_id)


@router.patch("/elderly-profiles/{elderly_id}", response_model=ElderlyProfileOut)
def update_elderly_profile(
    elderly_id: int,
    payload: ElderlyProfileUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = verify_elderly_access(db, current_user, elderly_id, require_write=True)
    if current_user.role.name in ("caregiver", "doctor"):
        # Caregivers/doctors update clinical notes/history via clinical endpoints, not core ownership
        allowed_fields = {"allergies", "medical_conditions", "medical_history"}
        updates = {k: v for k, v in payload.model_dump(exclude_none=True).items() if k in allowed_fields}
    else:
        updates = payload.model_dump(exclude_none=True)

    for field, value in updates.items():
        setattr(profile, field, value)

    log_audit_event(
        db,
        action="elderly_profile.update",
        resource_type="elderly_profile",
        user_id=current_user.id,
        resource_id=str(profile.id),
        request=request,
        details={"updated_fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(profile)
    return profile


# --- Family Access Permissions & Consent ---

@router.post("/elderly-profiles/{elderly_id}/family-permissions", response_model=FamilyPermissionOut)
def grant_or_update_family_permission(
    elderly_id: int,
    payload: FamilyLinkRequest,
    request: Request,
    current_user: User = Depends(
        require_roles("super_admin", "home_admin", "elderly", "family", "guardian")
    ),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id)

    target_user: User | None = None
    if payload.user_id:
        target_user = db.scalar(select(User).where(User.id == payload.user_id))
    elif payload.user_email:
        target_user = db.scalar(select(User).where(User.email == payload.user_email.lower()))

    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target family user not found.")

    fm = db.scalar(
        select(FamilyMember).where(
            FamilyMember.user_id == target_user.id,
            FamilyMember.elderly_id == elderly_id,
        )
    )
    if not fm:
        fm = FamilyMember(
            user_id=target_user.id,
            elderly_id=elderly_id,
            relationship_type=payload.relationship_type,
            is_primary_contact=payload.is_primary_contact,
            is_guardian=payload.is_guardian,
        )
        db.add(fm)
        db.flush()
    else:
        fm.relationship_type = payload.relationship_type
        fm.is_primary_contact = payload.is_primary_contact
        fm.is_guardian = payload.is_guardian

    perm = db.scalar(
        select(FamilyAccessPermission).where(
            FamilyAccessPermission.family_member_id == fm.id,
            FamilyAccessPermission.elderly_id == elderly_id,
        )
    )
    if not perm:
        perm = FamilyAccessPermission(
            family_member_id=fm.id,
            elderly_id=elderly_id,
            granted_by_user_id=current_user.id,
        )
        db.add(perm)

    perm.can_view_medications = payload.can_view_medications
    perm.can_manage_medications = payload.can_manage_medications
    perm.can_view_medical_records = payload.can_view_medical_records
    perm.can_upload_medical_records = payload.can_upload_medical_records
    perm.can_view_vitals = payload.can_view_vitals
    perm.can_receive_sos = payload.can_receive_sos
    perm.can_manage_appointments = payload.can_manage_appointments
    perm.revoked_at = None

    db.add(
        ConsentRecord(
            elderly_id=elderly_id,
            granted_to_user_id=target_user.id,
            consent_type="family_access_permission",
            granted_by_user_id=current_user.id,
            is_granted=True,
            notes=f"Permissions updated for {payload.relationship_type}",
        )
    )
    log_audit_event(
        db,
        action="family_permission.grant",
        resource_type="elderly_profile",
        user_id=current_user.id,
        resource_id=str(elderly_id),
        request=request,
        details={"target_user_id": target_user.id},
    )
    db.commit()
    return FamilyPermissionOut(
        family_member_id=fm.id,
        user_id=target_user.id,
        user_full_name=target_user.full_name,
        user_email=target_user.email,
        user_timezone=target_user.timezone,
        elderly_id=elderly_id,
        relationship_type=fm.relationship_type,
        is_primary_contact=fm.is_primary_contact,
        is_guardian=fm.is_guardian,
        can_view_medications=perm.can_view_medications,
        can_manage_medications=perm.can_manage_medications,
        can_view_medical_records=perm.can_view_medical_records,
        can_upload_medical_records=perm.can_upload_medical_records,
        can_view_vitals=perm.can_view_vitals,
        can_receive_sos=perm.can_receive_sos,
        can_manage_appointments=perm.can_manage_appointments,
        revoked_at=perm.revoked_at,
    )


@router.get("/elderly-profiles/{elderly_id}/family-permissions", response_model=list[FamilyPermissionOut])
def list_family_permissions(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id)
    rows = db.execute(
        select(FamilyMember, FamilyAccessPermission, User)
        .join(FamilyAccessPermission, FamilyAccessPermission.family_member_id == FamilyMember.id)
        .join(User, User.id == FamilyMember.user_id)
        .where(FamilyMember.elderly_id == elderly_id)
    ).all()
    return [
        FamilyPermissionOut(
            family_member_id=fm.id,
            user_id=u.id,
            user_full_name=u.full_name,
            user_email=u.email,
            user_timezone=u.timezone,
            elderly_id=elderly_id,
            relationship_type=fm.relationship_type,
            is_primary_contact=fm.is_primary_contact,
            is_guardian=fm.is_guardian,
            can_view_medications=perm.can_view_medications,
            can_manage_medications=perm.can_manage_medications,
            can_view_medical_records=perm.can_view_medical_records,
            can_upload_medical_records=perm.can_upload_medical_records,
            can_view_vitals=perm.can_view_vitals,
            can_receive_sos=perm.can_receive_sos,
            can_manage_appointments=perm.can_manage_appointments,
            revoked_at=perm.revoked_at,
        )
        for fm, perm, u in rows
    ]


@router.delete("/elderly-profiles/{elderly_id}/family-permissions/{family_member_id}")
def revoke_family_permission(
    elderly_id: int,
    family_member_id: int,
    request: Request,
    current_user: User = Depends(require_roles("super_admin", "home_admin", "elderly", "guardian")),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id)
    perm = db.scalar(
        select(FamilyAccessPermission).where(
            FamilyAccessPermission.family_member_id == family_member_id,
            FamilyAccessPermission.elderly_id == elderly_id,
        )
    )
    if not perm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permission record not found.")
    perm.revoked_at = utcnow()
    log_audit_event(
        db,
        action="family_permission.revoke",
        resource_type="elderly_profile",
        user_id=current_user.id,
        resource_id=str(elderly_id),
        request=request,
        details={"family_member_id": family_member_id},
    )
    db.commit()
    return {"message": "Family access permission revoked."}


# --- Caregiver Assignments ---

@router.post("/caregiver-assignments", response_model=CaregiverAssignOut, status_code=status.HTTP_201_CREATED)
def assign_caregiver(
    payload: CaregiverAssignRequest,
    request: Request,
    current_user: User = Depends(require_roles("super_admin", "home_admin", "family", "guardian", "elderly")),
    db: Session = Depends(get_db),
):
    profile = verify_elderly_access(db, current_user, payload.elderly_id)
    cg_user = db.scalar(select(User).where(User.id == payload.caregiver_user_id))
    if not cg_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Caregiver user not found.")

    assignment = CaregiverAssignment(
        caregiver_user_id=payload.caregiver_user_id,
        elderly_id=payload.elderly_id,
        facility_id=payload.facility_id or profile.facility_id,
        shift_name=payload.shift_name,
        shift_start_time=payload.shift_start_time,
        shift_end_time=payload.shift_end_time,
        is_primary=payload.is_primary,
        is_active=True,
    )
    db.add(assignment)
    log_audit_event(
        db,
        action="caregiver.assign",
        resource_type="caregiver_assignment",
        user_id=current_user.id,
        resource_id=str(payload.elderly_id),
        request=request,
        details={"caregiver_user_id": payload.caregiver_user_id},
    )
    db.commit()
    db.refresh(assignment)
    return CaregiverAssignOut(
        id=assignment.id,
        caregiver_user_id=assignment.caregiver_user_id,
        caregiver_name=cg_user.full_name,
        elderly_id=assignment.elderly_id,
        elderly_name=profile.full_name,
        facility_id=assignment.facility_id,
        shift_name=assignment.shift_name,
        shift_start_time=assignment.shift_start_time,
        shift_end_time=assignment.shift_end_time,
        is_primary=assignment.is_primary,
        is_active=assignment.is_active,
        assigned_at=assignment.assigned_at,
    )


@router.get("/caregiver-assignments", response_model=list[CaregiverAssignOut])
def list_caregiver_assignments(
    elderly_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(CaregiverAssignment, User, ElderlyProfile)
        .join(User, User.id == CaregiverAssignment.caregiver_user_id)
        .join(ElderlyProfile, ElderlyProfile.id == CaregiverAssignment.elderly_id)
        .where(CaregiverAssignment.is_active.is_(True))
    )
    if current_user.role.name == "caregiver":
        stmt = stmt.where(CaregiverAssignment.caregiver_user_id == current_user.id)
    elif elderly_id is not None:
        verify_elderly_access(db, current_user, elderly_id)
        stmt = stmt.where(CaregiverAssignment.elderly_id == elderly_id)
    else:
        accessible = get_accessible_elderly_ids(db, current_user)
        if not accessible:
            return []
        stmt = stmt.where(CaregiverAssignment.elderly_id.in_(accessible))

    rows = db.execute(stmt).all()
    return [
        CaregiverAssignOut(
            id=a.id,
            caregiver_user_id=a.caregiver_user_id,
            caregiver_name=u.full_name,
            elderly_id=a.elderly_id,
            elderly_name=ep.full_name,
            facility_id=a.facility_id,
            shift_name=a.shift_name,
            shift_start_time=a.shift_start_time,
            shift_end_time=a.shift_end_time,
            is_primary=a.is_primary,
            is_active=a.is_active,
            assigned_at=a.assigned_at,
        )
        for a, u, ep in rows
    ]


@router.post("/consents", response_model=ConsentOut, status_code=status.HTTP_201_CREATED)
def record_consent(
    payload: ConsentCreate,
    current_user: User = Depends(require_roles("super_admin", "home_admin", "elderly", "guardian", "family")),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, payload.elderly_id)
    rec = ConsentRecord(
        elderly_id=payload.elderly_id,
        granted_to_user_id=payload.granted_to_user_id,
        consent_type=payload.consent_type,
        granted_by_user_id=current_user.id,
        is_granted=payload.is_granted,
        notes=payload.notes,
        revoked_at_utc=None if payload.is_granted else utcnow(),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@router.get("/elderly-profiles/{elderly_id}/consents", response_model=list[ConsentOut])
def list_consents(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id)
    return list(
        db.scalars(
            select(ConsentRecord)
            .where(ConsentRecord.elderly_id == elderly_id)
            .order_by(ConsentRecord.id.desc())
        ).all()
    )
