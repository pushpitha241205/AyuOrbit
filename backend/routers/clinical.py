import uuid
from datetime import date, timezone
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db
from backend.models.care_network import ElderlyProfile
from backend.models.clinical import Appointment, HospitalVisit, MedicalRecord
from backend.models.user import User
from backend.schemas.clinical import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentUpdate,
    HospitalVisitCreate,
    HospitalVisitOut,
    MedicalRecordOut,
)
from backend.services.access_service import verify_elderly_access
from backend.services.audit_service import log_audit_event
from backend.services.auth_service import get_current_user, require_roles
from backend.services.notification_service import create_notification, get_family_sos_or_med_recipient_ids
from backend.services.timezone_service import ensure_utc, format_utc_for_timezone

router = APIRouter(tags=["Medical Records & Appointments"])

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".txt"}
BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _get_upload_root() -> Path:
    cfg = Path(get_settings().UPLOAD_DIR)
    return cfg.resolve() if cfg.is_absolute() else (BASE_DIR / cfg).resolve()


def _serialize_appointment(appt: Appointment, profile: ElderlyProfile, viewer: User) -> AppointmentOut:
    utc_dt = ensure_utc(appt.appointment_at_utc)
    return AppointmentOut(
        id=appt.id,
        elderly_id=appt.elderly_id,
        doctor_id=appt.doctor_id,
        doctor_name=appt.doctor_name,
        hospital_name=appt.hospital_name,
        appointment_at_utc=utc_dt,
        elderly_local_time=format_utc_for_timezone(utc_dt, profile.timezone, viewer.date_format),
        viewer_local_time=format_utc_for_timezone(utc_dt, viewer.timezone, viewer.date_format),
        reason=appt.reason,
        status=appt.status,
        follow_up_date=appt.follow_up_date,
        notes=appt.notes,
        reminder_sent=appt.reminder_sent,
        created_at=appt.created_at,
    )


def _serialize_record(rec: MedicalRecord) -> MedicalRecordOut:
    return MedicalRecordOut(
        id=rec.id,
        elderly_id=rec.elderly_id,
        hospital_visit_id=rec.hospital_visit_id,
        doctor_id=rec.doctor_id,
        report_type=rec.report_type,
        title=rec.title,
        hospital_name=rec.hospital_name,
        doctor_name=rec.doctor_name,
        visit_date=rec.visit_date,
        follow_up_date=rec.follow_up_date,
        file_mime_type=rec.file_mime_type,
        file_size_bytes=rec.file_size_bytes,
        notes=rec.notes,
        download_url=f"/api/v1/medical-records/{rec.id}/download",
        created_at=rec.created_at,
    )


# --- Hospital Visits ---

@router.post("/hospital-visits", response_model=HospitalVisitOut, status_code=status.HTTP_201_CREATED)
def create_hospital_visit(
    payload: HospitalVisitCreate,
    current_user: User = Depends(
        require_roles("super_admin", "home_admin", "family", "guardian", "caregiver", "doctor")
    ),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, payload.elderly_id, permission_flag="can_upload_medical_records")
    visit = HospitalVisit(**payload.model_dump())
    db.add(visit)
    db.commit()
    db.refresh(visit)
    return visit


@router.get("/elderly-profiles/{elderly_id}/hospital-visits", response_model=list[HospitalVisitOut])
def list_hospital_visits(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id, permission_flag="can_view_medical_records")
    return list(
        db.scalars(
            select(HospitalVisit)
            .where(HospitalVisit.elderly_id == elderly_id)
            .order_by(HospitalVisit.visit_date.desc())
        ).all()
    )


# --- Medical Records (Secure Upload & Download) ---

@router.post("/medical-records", response_model=MedicalRecordOut, status_code=status.HTTP_201_CREATED)
async def upload_medical_record(
    request: Request,
    elderly_id: int = Form(...),
    report_type: str = Form(...),
    title: str = Form(...),
    hospital_name: Optional[str] = Form(default=None),
    doctor_name: Optional[str] = Form(default=None),
    visit_date: Optional[date] = Form(default=None),
    follow_up_date: Optional[date] = Form(default=None),
    hospital_visit_id: Optional[int] = Form(default=None),
    notes: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id, permission_flag="can_upload_medical_records")

    orig_ext = Path(file.filename or "").suffix.lower()
    if orig_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    content = await file.read()
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.",
        )

    upload_root = _get_upload_root()
    target_dir = upload_root / f"elderly_{elderly_id}"
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_filename = f"{uuid.uuid4().hex}{orig_ext}"
    dest_path = target_dir / safe_filename
    dest_path.write_bytes(content)

    rel_path = str(dest_path.relative_to(upload_root))
    rec = MedicalRecord(
        elderly_id=elderly_id,
        hospital_visit_id=hospital_visit_id,
        uploaded_by_user_id=current_user.id,
        report_type=report_type,
        title=title.strip(),
        hospital_name=hospital_name,
        doctor_name=doctor_name,
        visit_date=visit_date,
        follow_up_date=follow_up_date,
        file_path=rel_path,
        file_mime_type=file.content_type,
        file_size_bytes=len(content),
        notes=notes,
    )
    db.add(rec)
    db.flush()

    log_audit_event(
        db,
        action="medical_record.upload",
        resource_type="medical_record",
        user_id=current_user.id,
        resource_id=str(rec.id),
        request=request,
        details={"elderly_id": elderly_id, "report_type": report_type},
    )
    db.commit()
    db.refresh(rec)
    return _serialize_record(rec)


@router.get("/elderly-profiles/{elderly_id}/medical-records", response_model=list[MedicalRecordOut])
def list_medical_records(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id, permission_flag="can_view_medical_records")
    recs = list(
        db.scalars(
            select(MedicalRecord)
            .where(MedicalRecord.elderly_id == elderly_id)
            .order_by(MedicalRecord.created_at.desc())
        ).all()
    )
    return [_serialize_record(r) for r in recs]


@router.get("/medical-records/{record_id}/download")
def download_medical_record(
    record_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.scalar(select(MedicalRecord).where(MedicalRecord.id == record_id))
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medical record not found.")

    verify_elderly_access(db, current_user, rec.elderly_id, permission_flag="can_view_medical_records")
    upload_root = _get_upload_root()
    file_path = (upload_root / rec.file_path).resolve()
    if not file_path.is_relative_to(upload_root) or not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found.")

    log_audit_event(
        db,
        action="medical_record.download",
        resource_type="medical_record",
        user_id=current_user.id,
        resource_id=str(rec.id),
        request=request,
    )
    db.commit()
    return FileResponse(
        path=str(file_path),
        media_type=rec.file_mime_type or "application/octet-stream",
        filename=f"{rec.title.replace(' ', '_')}{file_path.suffix}",
    )


# --- Doctor Appointments ---

@router.post("/appointments", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def book_appointment(
    payload: AppointmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = verify_elderly_access(
        db, current_user, payload.elderly_id, permission_flag="can_manage_appointments"
    )
    tz_name = payload.timezone or profile.timezone
    tz = ZoneInfo(tz_name)
    dt = payload.appointment_datetime_local
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    appt_utc = dt.astimezone(timezone.utc)

    appt = Appointment(
        elderly_id=profile.id,
        doctor_id=payload.doctor_id,
        created_by_user_id=current_user.id,
        doctor_name=payload.doctor_name.strip(),
        hospital_name=payload.hospital_name.strip(),
        appointment_at_utc=appt_utc,
        timezone=tz_name,
        reason=payload.reason.strip(),
        follow_up_date=payload.follow_up_date,
        notes=payload.notes,
    )
    db.add(appt)
    db.flush()

    local_str = format_utc_for_timezone(appt_utc, profile.timezone)["formatted_datetime"]
    for uid in get_family_sos_or_med_recipient_ids(db, profile.id):
        create_notification(
            db,
            user_id=uid,
            elderly_id=profile.id,
            category="appointment_booked",
            title=f"Appointment Scheduled: {appt.doctor_name}",
            body=f"{profile.full_name} has an appointment at {appt.hospital_name} on {local_str}.",
        )
    if profile.user_id:
        create_notification(
            db,
            user_id=profile.user_id,
            elderly_id=profile.id,
            category="appointment_booked",
            title=f"Upcoming Doctor Visit: {appt.doctor_name}",
            body=f"Scheduled on {local_str} at {appt.hospital_name} ({appt.reason}).",
        )

    db.commit()
    db.refresh(appt)
    return _serialize_appointment(appt, profile, current_user)


@router.get("/elderly-profiles/{elderly_id}/appointments", response_model=list[AppointmentOut])
def list_appointments(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = verify_elderly_access(db, current_user, elderly_id)
    appts = list(
        db.scalars(
            select(Appointment)
            .where(Appointment.elderly_id == elderly_id)
            .order_by(Appointment.appointment_at_utc.desc())
        ).all()
    )
    return [_serialize_appointment(a, profile, current_user) for a in appts]


@router.patch("/appointments/{appointment_id}", response_model=AppointmentOut)
def update_appointment(
    appointment_id: int,
    payload: AppointmentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appt = db.scalar(select(Appointment).where(Appointment.id == appointment_id))
    if not appt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    profile = verify_elderly_access(
        db, current_user, appt.elderly_id, permission_flag="can_manage_appointments"
    )
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(appt, field, value)
    db.commit()
    db.refresh(appt)
    return _serialize_appointment(appt, profile, current_user)
