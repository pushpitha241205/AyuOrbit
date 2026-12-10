from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Optional
import uuid
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings

from backend.database import get_db, utcnow
from backend.models.care_network import ElderlyProfile
from backend.models.medication import (
    MedicationLog,
    Medicine,
    MedicineInventory,
    MedicinePurchase,
)
from backend.models.monitoring import CaregiverTask
from backend.models.user import User
from backend.schemas.medication import (
    CaregiverResolveRequest,
    ConfirmDoseRequest,
    InventoryAdjustRequest,
    InventoryOut,
    MedicationLogOut,
    MedicineCreate,
    MedicineOut,
    PurchaseCreate,
)
from backend.services.access_service import verify_elderly_access
from backend.services.audit_service import log_audit_event
from backend.services.auth_service import get_current_user, require_roles
from backend.services.medication_service import (
    compute_estimated_finish_date,
    confirm_dose,
    create_medicine_with_schedule,
    dismiss_alarm,
    evaluate_escalations,
    generate_logs_for_date,
    record_medicine_purchase,
    serialize_inventory,
    serialize_log,
    serialize_medicine,
)

router = APIRouter(tags=["Smart Medicine & Inventory"])

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _get_med_image_dir() -> Path:
    cfg = Path(get_settings().UPLOAD_DIR)
    root = cfg.resolve() if cfg.is_absolute() else (BASE_DIR / cfg).resolve()
    d = root / "medicine_images"
    d.mkdir(parents=True, exist_ok=True)
    return d


@router.post("/medicines/upload-image")
async def upload_medicine_image(
    file: UploadFile = File(...),
    current_user: User = Depends(
        require_roles("super_admin", "home_admin", "family", "guardian", "caregiver", "doctor")
    ),
):
    """Upload a reference tablet/strip photo for visual recognition by elderly users."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image format. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}",
        )
    content = await file.read()
    max_bytes = get_settings().MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image file is too large.",
        )
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = _get_med_image_dir() / filename
    dest.write_bytes(content)
    return {"image_url": f"/api/v1/medicines/images/{filename}"}


@router.get("/medicines/images/{filename}")
def get_medicine_image(filename: str):
    """Serve uploaded tablet photo safely."""
    safe_name = Path(filename).name
    img_dir = _get_med_image_dir()
    target = (img_dir / safe_name).resolve()
    if not target.is_relative_to(img_dir) or not target.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine image not found.")
    return FileResponse(path=str(target))


@router.post("/medicines", response_model=MedicineOut, status_code=status.HTTP_201_CREATED)
def add_medicine(
    payload: MedicineCreate,
    request: Request,
    current_user: User = Depends(
        require_roles("super_admin", "home_admin", "elderly", "family", "guardian", "caregiver", "doctor")
    ),
    db: Session = Depends(get_db),
):
    profile = verify_elderly_access(
        db, current_user, payload.elderly_id, permission_flag="can_manage_medications"
    )
    med_out = create_medicine_with_schedule(db, payload, current_user, profile)
    log_audit_event(
        db,
        action="medicine.create",
        resource_type="medicine",
        user_id=current_user.id,
        resource_id=str(med_out.id),
        request=request,
        details={"elderly_id": profile.id, "name": med_out.name},
    )
    db.commit()
    return med_out


@router.get("/elderly-profiles/{elderly_id}/medicines", response_model=list[MedicineOut])
def list_medicines(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id, permission_flag="can_view_medications")
    meds = list(
        db.scalars(
            select(Medicine)
            .where(Medicine.elderly_id == elderly_id, Medicine.is_active.is_(True))
            .order_by(Medicine.id.asc())
        ).all()
    )
    return [serialize_medicine(db, m) for m in meds]


@router.get("/elderly-profiles/{elderly_id}/medication-logs", response_model=list[MedicationLogOut])
def list_medication_logs(
    elderly_id: int,
    days: int = Query(default=1, ge=1, le=30),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = verify_elderly_access(db, current_user, elderly_id, permission_flag="can_view_medications")
    local_today = utcnow().astimezone(ZoneInfo(profile.timezone)).date()
    generate_logs_for_date(db, profile, local_today)
    db.commit()

    since_utc = utcnow() - timedelta(days=days)
    rows = db.execute(
        select(MedicationLog, Medicine)
        .join(Medicine, Medicine.id == MedicationLog.medicine_id)
        .where(
            MedicationLog.elderly_id == elderly_id,
            MedicationLog.scheduled_for_utc >= since_utc,
        )
        .order_by(MedicationLog.scheduled_for_utc.asc())
    ).all()
    return [serialize_log(log, med, profile, current_user) for log, med in rows]


@router.post("/medication-logs/{log_id}/confirm", response_model=MedicationLogOut)
def confirm_medication_log(
    log_id: int,
    payload: ConfirmDoseRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    log = db.scalar(select(MedicationLog).where(MedicationLog.id == log_id))
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication log not found.")

    profile = verify_elderly_access(db, current_user, log.elderly_id, permission_flag="can_view_medications")
    updated = confirm_dose(db, log, current_user, payload.confirmation_method)
    med = db.scalar(select(Medicine).where(Medicine.id == updated.medicine_id))
    log_audit_event(
        db,
        action="medication.confirm",
        resource_type="medication_log",
        user_id=current_user.id,
        resource_id=str(updated.id),
        request=request,
        details={"method": payload.confirmation_method, "status": updated.status},
    )
    db.commit()
    return serialize_log(updated, med, profile, current_user)


@router.post("/medication-logs/{log_id}/dismiss-alarm", response_model=MedicationLogOut)
def dismiss_medication_alarm(
    log_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Dismiss reminder alarm without confirming consumption or deducting inventory."""
    log = db.scalar(select(MedicationLog).where(MedicationLog.id == log_id))
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication log not found.")

    profile = verify_elderly_access(db, current_user, log.elderly_id, permission_flag="can_view_medications")
    updated = dismiss_alarm(db, log)
    med = db.scalar(select(Medicine).where(Medicine.id == updated.medicine_id))
    return serialize_log(updated, med, profile, current_user)


@router.post("/medication-logs/{log_id}/caregiver-resolve", response_model=MedicationLogOut)
def caregiver_resolve_dose(
    log_id: int,
    payload: CaregiverResolveRequest,
    current_user: User = Depends(require_roles("caregiver", "home_admin", "super_admin")),
    db: Session = Depends(get_db),
):
    log = db.scalar(select(MedicationLog).where(MedicationLog.id == log_id))
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication log not found.")

    profile = verify_elderly_access(db, current_user, log.elderly_id)
    log.caregiver_acknowledged_at_utc = utcnow()
    log.caregiver_user_id = current_user.id
    log.resolution_notes = payload.resolution_notes

    if payload.mark_as_taken and log.status != "self_confirmed":
        confirm_dose(db, log, current_user, "caregiver_assisted")
    else:
        db.commit()

    # Complete linked caregiver task if present
    task = db.scalar(select(CaregiverTask).where(CaregiverTask.medication_log_id == log.id))
    if task and task.status != "completed":
        task.status = "completed"
        task.completed_at_utc = utcnow()
        task.notes = payload.resolution_notes
        db.commit()

    med = db.scalar(select(Medicine).where(Medicine.id == log.medicine_id))
    db.refresh(log)
    return serialize_log(log, med, profile, current_user)


@router.post("/medications/evaluate-escalations")
def run_escalation_check(
    elderly_id: Optional[int] = None,
    simulated_now_utc: Optional[datetime] = None,
    current_user: User = Depends(require_roles("super_admin", "home_admin", "caregiver", "family", "guardian")),
    db: Session = Depends(get_db),
):
    """Evaluate overdue doses and trigger configured reminder/caregiver/family escalations."""
    if elderly_id is not None:
        verify_elderly_access(db, current_user, elderly_id)
    return evaluate_escalations(db, elderly_id=elderly_id, now_override=simulated_now_utc)


# --- Phase 4: Inventory, Purchases & Expiry ---

@router.get("/elderly-profiles/{elderly_id}/inventory", response_model=list[InventoryOut])
def get_elderly_inventory(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id, permission_flag="can_view_medications")
    rows = db.execute(
        select(MedicineInventory, Medicine)
        .join(Medicine, Medicine.id == MedicineInventory.medicine_id)
        .where(MedicineInventory.elderly_id == elderly_id)
        .order_by(Medicine.name.asc())
    ).all()
    return [serialize_inventory(inv, med.name) for inv, med in rows]


@router.post("/medicines/{medicine_id}/purchases", response_model=InventoryOut)
def add_medicine_purchase(
    medicine_id: int,
    payload: PurchaseCreate,
    current_user: User = Depends(
        require_roles("super_admin", "home_admin", "family", "guardian", "caregiver")
    ),
    db: Session = Depends(get_db),
):
    med = db.scalar(select(Medicine).where(Medicine.id == medicine_id))
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found.")
    verify_elderly_access(db, current_user, med.elderly_id, permission_flag="can_manage_medications")
    return record_medicine_purchase(db, med, payload, current_user)


@router.get("/medicines/{medicine_id}/purchases")
def list_medicine_purchases(
    medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = db.scalar(select(Medicine).where(Medicine.id == medicine_id))
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found.")
    verify_elderly_access(db, current_user, med.elderly_id, permission_flag="can_view_medications")
    purchases = list(
        db.scalars(
            select(MedicinePurchase)
            .where(MedicinePurchase.medicine_id == medicine_id)
            .order_by(MedicinePurchase.purchase_date.desc())
        ).all()
    )
    return [
        {
            "id": p.id,
            "quantity_added": p.quantity_added,
            "strips_count": p.strips_count,
            "purchase_date": p.purchase_date.isoformat(),
            "expiry_date": p.expiry_date.isoformat() if p.expiry_date else None,
            "cost_amount": str(p.cost_amount) if p.cost_amount is not None else None,
            "currency_code": p.currency_code,
            "pharmacy_name": p.pharmacy_name,
        }
        for p in purchases
    ]


@router.patch("/medicines/{medicine_id}/inventory", response_model=InventoryOut)
def adjust_medicine_inventory(
    medicine_id: int,
    payload: InventoryAdjustRequest,
    current_user: User = Depends(
        require_roles("super_admin", "home_admin", "family", "guardian", "caregiver")
    ),
    db: Session = Depends(get_db),
):
    med = db.scalar(select(Medicine).where(Medicine.id == medicine_id))
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found.")
    verify_elderly_access(db, current_user, med.elderly_id, permission_flag="can_manage_medications")

    inv = db.scalar(select(MedicineInventory).where(MedicineInventory.medicine_id == medicine_id))
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory record not found.")

    inv.remaining_quantity = payload.remaining_quantity
    if payload.refill_threshold is not None:
        inv.refill_threshold = payload.refill_threshold
    if payload.expiry_date is not None:
        inv.expiry_date = payload.expiry_date
        inv.expiry_alert_sent = False
    if inv.remaining_quantity > Decimal(inv.refill_threshold):
        inv.low_stock_alert_sent = False
    inv.estimated_finish_date = compute_estimated_finish_date(db, med.id, inv.remaining_quantity)
    db.commit()
    db.refresh(inv)
    return serialize_inventory(inv, med.name)
