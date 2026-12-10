from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from math import floor
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import utcnow
from backend.models.care_network import ElderlyProfile
from backend.models.medication import (
    MedicationLog,
    Medicine,
    MedicineInventory,
    MedicinePurchase,
    MedicineSchedule,
)
from backend.models.monitoring import CaregiverTask
from backend.models.user import User
from backend.schemas.medication import (
    InventoryOut,
    MedicationLogOut,
    MedicineCreate,
    MedicineOut,
    PurchaseCreate,
    ScheduleOut,
)
from backend.services.notification_service import (
    create_notification,
    get_assigned_caregiver_ids,
    get_family_sos_or_med_recipient_ids,
    schedule_ws_broadcast,
)
from backend.services.timezone_service import ensure_utc, format_utc_for_timezone


def compute_estimated_finish_date(
    db: Session, medicine_id: int, remaining_qty: Decimal, ref_date: Optional[date] = None
) -> Optional[date]:
    if remaining_qty <= 0:
        return ref_date or utcnow().date()
    schedules = list(
        db.scalars(
            select(MedicineSchedule).where(
                MedicineSchedule.medicine_id == medicine_id,
                MedicineSchedule.is_active.is_(True),
            )
        ).all()
    )
    daily_units = sum((s.dosage_units for s in schedules), Decimal("0"))
    if daily_units <= 0:
        return None
    days_left = floor(float(remaining_qty / daily_units))
    base = ref_date or utcnow().date()
    return base + timedelta(days=days_left)


def serialize_inventory(inv: MedicineInventory, med_name: Optional[str] = None) -> InventoryOut:
    today = utcnow().date()
    is_expired = bool(inv.expiry_date and inv.expiry_date < today)
    is_expiring_soon = bool(inv.expiry_date and today <= inv.expiry_date <= today + timedelta(days=14))
    is_low = inv.remaining_quantity <= Decimal(inv.refill_threshold)
    return InventoryOut(
        id=inv.id,
        medicine_id=inv.medicine_id,
        medicine_name=med_name,
        elderly_id=inv.elderly_id,
        total_purchased=inv.total_purchased,
        remaining_quantity=inv.remaining_quantity,
        refill_threshold=inv.refill_threshold,
        latest_purchase_date=inv.latest_purchase_date,
        expiry_date=inv.expiry_date,
        estimated_finish_date=inv.estimated_finish_date,
        is_low_stock=is_low,
        is_expiring_soon=is_expiring_soon,
        is_expired=is_expired,
    )


def serialize_medicine(db: Session, med: Medicine) -> MedicineOut:
    schedules = list(
        db.scalars(
            select(MedicineSchedule)
            .where(MedicineSchedule.medicine_id == med.id)
            .order_by(MedicineSchedule.scheduled_time_local.asc())
        ).all()
    )
    inv = db.scalar(select(MedicineInventory).where(MedicineInventory.medicine_id == med.id))
    return MedicineOut(
        id=med.id,
        elderly_id=med.elderly_id,
        doctor_id=med.doctor_id,
        name=med.name,
        dosage=med.dosage,
        form_type=med.form_type,
        quantity_per_strip=med.quantity_per_strip,
        daily_frequency=med.daily_frequency,
        food_instruction=med.food_instruction,
        start_date=med.start_date,
        end_date=med.end_date,
        medicine_image_url=med.medicine_image_url,
        prescription_attachment_url=med.prescription_attachment_url,
        notes=med.notes,
        is_active=med.is_active,
        schedules=[ScheduleOut.model_validate(s) for s in schedules],
        inventory=serialize_inventory(inv, med.name) if inv else None,
    )


def create_medicine_with_schedule(
    db: Session,
    payload: MedicineCreate,
    creator: User,
    profile: ElderlyProfile,
) -> MedicineOut:
    med = Medicine(
        elderly_id=profile.id,
        doctor_id=payload.doctor_id,
        created_by_user_id=creator.id,
        name=payload.name.strip(),
        dosage=payload.dosage.strip(),
        form_type=payload.form_type,
        quantity_per_strip=payload.quantity_per_strip,
        daily_frequency=payload.daily_frequency,
        food_instruction=payload.food_instruction,
        start_date=payload.start_date,
        end_date=payload.end_date,
        medicine_image_url=payload.medicine_image_url,
        prescription_attachment_url=payload.prescription_attachment_url,
        notes=payload.notes,
    )
    db.add(med)
    db.flush()

    created_schedules: list[MedicineSchedule] = []
    for s in payload.schedules:
        sched = MedicineSchedule(
            medicine_id=med.id,
            elderly_id=profile.id,
            scheduled_time_local=s.scheduled_time_local,
            timezone=profile.timezone,
            dosage_units=s.dosage_units,
            first_reminder_offset_min=s.first_reminder_offset_min,
            second_reminder_offset_min=s.second_reminder_offset_min,
            caregiver_escalate_min=s.caregiver_escalate_min,
            family_escalate_min=s.family_escalate_min,
            voice_call_escalate_min=s.voice_call_escalate_min,
        )
        db.add(sched)
        created_schedules.append(sched)
    db.flush()

    est_finish = compute_estimated_finish_date(db, med.id, Decimal(payload.initial_quantity))
    inv = MedicineInventory(
        medicine_id=med.id,
        elderly_id=profile.id,
        total_purchased=payload.initial_quantity,
        remaining_quantity=Decimal(payload.initial_quantity),
        refill_threshold=payload.refill_threshold,
        latest_purchase_date=payload.purchase_date,
        expiry_date=payload.expiry_date,
        estimated_finish_date=est_finish,
    )
    db.add(inv)
    db.flush()

    if payload.initial_quantity > 0:
        db.add(
            MedicinePurchase(
                inventory_id=inv.id,
                medicine_id=med.id,
                elderly_id=profile.id,
                quantity_added=payload.initial_quantity,
                purchase_date=payload.purchase_date or utcnow().date(),
                expiry_date=payload.expiry_date,
                currency_code=creator.currency_code,
                recorded_by_user_id=creator.id,
            )
        )

    # Generate today's medication log slots for the elderly person's local date
    generate_logs_for_date(db, profile, utcnow().astimezone(ZoneInfo(profile.timezone)).date(), [med.id])
    db.commit()
    return serialize_medicine(db, med)


def generate_logs_for_date(
    db: Session,
    profile: ElderlyProfile,
    local_date: date,
    medicine_ids: Optional[list[int]] = None,
) -> list[MedicationLog]:
    """Ensure scheduled MedicationLog rows exist in UTC for a given elderly local date."""
    stmt = (
        select(MedicineSchedule, Medicine)
        .join(Medicine, Medicine.id == MedicineSchedule.medicine_id)
        .where(
            MedicineSchedule.elderly_id == profile.id,
            MedicineSchedule.is_active.is_(True),
            Medicine.is_active.is_(True),
            Medicine.start_date <= local_date,
        )
    )
    if medicine_ids:
        stmt = stmt.where(Medicine.id.in_(medicine_ids))

    rows = db.execute(stmt).all()
    created: list[MedicationLog] = []
    tz = ZoneInfo(profile.timezone)

    for sched, med in rows:
        if med.end_date and local_date > med.end_date:
            continue
        local_dt = datetime.combine(local_date, sched.scheduled_time_local, tzinfo=tz)
        utc_dt = local_dt.astimezone(timezone.utc)
        existing = db.scalar(
            select(MedicationLog).where(
                MedicationLog.schedule_id == sched.id,
                MedicationLog.scheduled_for_utc == utc_dt,
            )
        )
        if not existing:
            log = MedicationLog(
                schedule_id=sched.id,
                medicine_id=med.id,
                elderly_id=profile.id,
                scheduled_for_utc=utc_dt,
                status="scheduled",
            )
            db.add(log)
            created.append(log)
    db.flush()
    return created


def _check_inventory_alerts(db: Session, inv: MedicineInventory, med: Medicine, profile: ElderlyProfile) -> None:
    today = utcnow().date()
    recipients = get_family_sos_or_med_recipient_ids(db, profile.id, sos_only=False)

    if inv.remaining_quantity <= Decimal(inv.refill_threshold) and not inv.low_stock_alert_sent:
        for uid in recipients:
            create_notification(
                db,
                user_id=uid,
                elderly_id=profile.id,
                category="refill_alert",
                title=f"Low Stock Alert: {med.name}",
                body=(
                    f"{profile.full_name}'s {med.name} ({med.dosage}) has {inv.remaining_quantity} "
                    f"units left (threshold: {inv.refill_threshold})."
                ),
            )
        inv.low_stock_alert_sent = True

    if inv.expiry_date and inv.expiry_date <= today + timedelta(days=14) and not inv.expiry_alert_sent:
        for uid in recipients:
            create_notification(
                db,
                user_id=uid,
                elderly_id=profile.id,
                category="expiry_alert",
                title=f"Medicine Expiry Warning: {med.name}",
                body=f"{med.name} for {profile.full_name} expires on {inv.expiry_date.isoformat()}.",
            )
        inv.expiry_alert_sent = True


def _deduct_inventory_on_confirmation(
    db: Session, log: MedicationLog, med: Medicine, profile: ElderlyProfile
) -> None:
    inv = db.scalar(select(MedicineInventory).where(MedicineInventory.medicine_id == med.id))
    sched = db.scalar(select(MedicineSchedule).where(MedicineSchedule.id == log.schedule_id))
    if not inv or not sched:
        return
    new_qty = max(Decimal("0.00"), inv.remaining_quantity - sched.dosage_units)
    inv.remaining_quantity = new_qty
    inv.estimated_finish_date = compute_estimated_finish_date(db, med.id, new_qty)
    _check_inventory_alerts(db, inv, med, profile)


def confirm_dose(
    db: Session,
    log: MedicationLog,
    actor: User,
    method: str,
) -> MedicationLog:
    if log.status == "self_confirmed":
        return log

    med = db.scalar(select(Medicine).where(Medicine.id == log.medicine_id))
    profile = db.scalar(select(ElderlyProfile).where(ElderlyProfile.id == log.elderly_id))

    if method == "sensor_access":
        log.status = "sensor_detected_access"
    else:
        log.status = "self_confirmed"
        log.confirmed_at_utc = utcnow()
        log.confirmed_by_user_id = actor.id
        if med and profile:
            _deduct_inventory_on_confirmation(db, log, med, profile)

    log.confirmation_method = method

    # Notify authorized family members & guardians when self_confirmed (in-app + email + live WebSocket)
    if log.status == "self_confirmed" and med and profile:
        recipients = get_family_sos_or_med_recipient_ids(db, profile.id, sos_only=False)
        elderly_time = format_utc_for_timezone(log.confirmed_at_utc, profile.timezone)["formatted_time"]
        notify_targets = [uid for uid in recipients if uid != actor.id]
        for uid in notify_targets:
            create_notification(
                db,
                user_id=uid,
                elderly_id=profile.id,
                channel="email",
                category="medication_confirmed",
                title=f"Tablet Taken: {profile.full_name} took {med.name}",
                body=f"Good news! {profile.full_name} confirmed taking {med.name} ({med.dosage}) at {elderly_time} ({profile.timezone}).",
                metadata={"medication_log_id": log.id, "confirmed_at_utc": log.confirmed_at_utc.isoformat()},
            )
        db.commit()
        schedule_ws_broadcast(
            notify_targets,
            {
                "event": "medication_confirmed_live",
                "medication_log_id": log.id,
                "elderly_id": profile.id,
                "elderly_name": profile.full_name,
                "medicine_name": med.name,
                "confirmed_time_local": elderly_time,
            },
        )
    else:
        db.commit()
    db.refresh(log)
    return log


def dismiss_alarm(db: Session, log: MedicationLog) -> MedicationLog:
    """Record alarm dismissal without marking taken and without deducting inventory."""
    log.alarm_dismissed_at_utc = utcnow()
    if log.status == "scheduled":
        log.status = "unconfirmed"
    db.commit()
    db.refresh(log)
    return log


def evaluate_escalations(db: Session, elderly_id: Optional[int] = None, now_override: Optional[datetime] = None) -> dict:
    """Evaluate open doses against configurable schedule escalation offsets and push live alarms + emails."""
    now = ensure_utc(now_override or utcnow())

    # Ensure today's scheduled logs exist before evaluating escalations
    prof_stmt = select(ElderlyProfile).where(ElderlyProfile.is_active.is_(True))
    if elderly_id is not None:
        prof_stmt = prof_stmt.where(ElderlyProfile.id == elderly_id)
    for prof in db.scalars(prof_stmt).all():
        local_today = now.astimezone(ZoneInfo(prof.timezone)).date()
        generate_logs_for_date(db, prof, local_today)

    stmt = (
        select(MedicationLog, MedicineSchedule, Medicine, ElderlyProfile)
        .join(MedicineSchedule, MedicineSchedule.id == MedicationLog.schedule_id)
        .join(Medicine, Medicine.id == MedicationLog.medicine_id)
        .join(ElderlyProfile, ElderlyProfile.id == MedicationLog.elderly_id)
        .where(MedicationLog.status.in_(["scheduled", "unconfirmed"]))
    )
    if elderly_id is not None:
        stmt = stmt.where(MedicationLog.elderly_id == elderly_id)

    rows = db.execute(stmt).all()
    escalated_count = 0
    missed_count = 0
    pending_ws: list[tuple[list[int], dict]] = []

    for log, sched, med, profile in rows:
        sched_utc = ensure_utc(log.scheduled_for_utc)
        elapsed_min = (now - sched_utc).total_seconds() / 60.0
        if elapsed_min < 0:
            continue

        sched_local_str = format_utc_for_timezone(sched_utc, profile.timezone)["formatted_time"]

        # Level 5: optional automated voice call
        if (
            sched.voice_call_escalate_min is not None
            and elapsed_min >= sched.voice_call_escalate_min
            and log.escalation_level < 5
        ):
            log.escalation_level = 5
            if profile.user_id:
                create_notification(
                    db,
                    user_id=profile.user_id,
                    elderly_id=profile.id,
                    channel="voice_call",
                    category="medication_voice_call",
                    title=f"Automated Reminder Call: {med.name}",
                    body=f"Reminder call for {med.name} ({med.dosage}).",
                )
            escalated_count += 1

        # Level 4: guardian/family escalation (in-app + real SMTP email + WebSocket alarm) + mark missed
        elif elapsed_min >= sched.family_escalate_min and log.escalation_level < 4:
            log.escalation_level = 4
            log.status = "missed"
            missed_count += 1
            escalated_count += 1
            fam_ids = get_family_sos_or_med_recipient_ids(db, profile.id, sos_only=False)
            for uid in fam_ids:
                create_notification(
                    db,
                    user_id=uid,
                    elderly_id=profile.id,
                    channel="email",
                    category="medication_missed",
                    title=f"ALARM: Missed Medicine for {profile.full_name} ({med.name})",
                    body=(
                        f"URGENT CARE ALERT\n\n"
                        f"{profile.full_name} did NOT confirm taking {med.name} ({med.dosage}) "
                        f"scheduled at {sched_local_str} ({profile.timezone}).\n"
                        f"Escalated after {sched.family_escalate_min} minutes without confirmation.\n\n"
                        f"Please check on {profile.full_name} or call immediately.\n— AyuOrbit"
                    ),
                    metadata={"medication_log_id": log.id, "scheduled_time": sched_local_str},
                )
            pending_ws.append((
                fam_ids,
                {
                    "event": "medication_missed_alarm",
                    "medication_log_id": log.id,
                    "elderly_id": profile.id,
                    "elderly_name": profile.full_name,
                    "medicine_name": med.name,
                    "dosage": med.dosage,
                    "scheduled_time_local": sched_local_str,
                    "message": f"{profile.full_name} missed {med.name} ({med.dosage}) scheduled at {sched_local_str}!",
                },
            ))

        # Level 3: caregiver escalation + CaregiverTask
        elif elapsed_min >= sched.caregiver_escalate_min and log.escalation_level < 3:
            log.escalation_level = 3
            escalated_count += 1
            cg_ids = get_assigned_caregiver_ids(db, profile.id)
            for cg_id in cg_ids:
                create_notification(
                    db,
                    user_id=cg_id,
                    elderly_id=profile.id,
                    channel="email",
                    category="medication_caregiver_escalation",
                    title=f"Caregiver Follow-Up Needed: {med.name}",
                    body=f"Please verify {profile.full_name}'s {med.name} ({med.dosage}) dose scheduled at {sched_local_str}.",
                    metadata={"medication_log_id": log.id},
                )
                existing_task = db.scalar(
                    select(CaregiverTask).where(CaregiverTask.medication_log_id == log.id)
                )
                if not existing_task:
                    db.add(
                        CaregiverTask(
                            elderly_id=profile.id,
                            caregiver_user_id=cg_id,
                            medication_log_id=log.id,
                            task_type="medication_followup",
                            title=f"Follow up on {med.name} for {profile.full_name}",
                            description=f"Unconfirmed dose scheduled at {sched_utc.isoformat()}",
                            status="pending",
                            due_at_utc=now + timedelta(minutes=15),
                        )
                    )
            pending_ws.append((
                cg_ids,
                {
                    "event": "medication_missed_alarm",
                    "medication_log_id": log.id,
                    "elderly_id": profile.id,
                    "elderly_name": profile.full_name,
                    "medicine_name": med.name,
                    "dosage": med.dosage,
                    "scheduled_time_local": sched_local_str,
                    "message": f"Caregiver follow-up needed for {profile.full_name}: {med.name} ({sched_local_str}).",
                },
            ))

        # Level 2: second reminder alarm to elderly
        elif elapsed_min >= sched.second_reminder_offset_min and log.escalation_level < 2:
            log.escalation_level = 2
            escalated_count += 1
            if profile.user_id:
                create_notification(
                    db,
                    user_id=profile.user_id,
                    elderly_id=profile.id,
                    category="medication_second_reminder",
                    title=f"Second Reminder: {med.name}",
                    body=f"Please take {med.name} ({med.dosage}) and press 'I HAVE TAKEN MY MEDICINE'.",
                )
                pending_ws.append((
                    [profile.user_id],
                    {
                        "event": "medication_alarm",
                        "medication_log_id": log.id,
                        "medicine_name": med.name,
                        "dosage": med.dosage,
                        "food_instruction": med.food_instruction,
                        "medicine_image_url": med.medicine_image_url,
                        "scheduled_time_local": sched_local_str,
                        "level": 2,
                    },
                ))

        # Level 1: first reminder alarm to elderly
        elif elapsed_min >= sched.first_reminder_offset_min and log.escalation_level < 1:
            log.escalation_level = 1
            escalated_count += 1
            if profile.user_id:
                create_notification(
                    db,
                    user_id=profile.user_id,
                    elderly_id=profile.id,
                    category="medication_first_reminder",
                    title=f"Medicine Reminder: {med.name}",
                    body=f"Time for {med.name} ({med.dosage}) ({med.food_instruction.replace('_', ' ')}).",
                )
                pending_ws.append((
                    [profile.user_id],
                    {
                        "event": "medication_alarm",
                        "medication_log_id": log.id,
                        "medicine_name": med.name,
                        "dosage": med.dosage,
                        "food_instruction": med.food_instruction,
                        "medicine_image_url": med.medicine_image_url,
                        "scheduled_time_local": sched_local_str,
                        "level": 1,
                    },
                ))

    db.commit()
    for user_ids, ws_payload in pending_ws:
        schedule_ws_broadcast(user_ids, ws_payload)
    return {"evaluated": len(rows), "escalated": escalated_count, "marked_missed": missed_count}


def serialize_log(
    log: MedicationLog, med: Medicine, profile: ElderlyProfile, viewer: User
) -> MedicationLogOut:
    return MedicationLogOut(
        id=log.id,
        schedule_id=log.schedule_id,
        medicine_id=log.medicine_id,
        medicine_name=med.name,
        dosage=med.dosage,
        food_instruction=med.food_instruction,
        medicine_image_url=med.medicine_image_url,
        elderly_id=log.elderly_id,
        scheduled_for_utc=ensure_utc(log.scheduled_for_utc),
        elderly_local_time=format_utc_for_timezone(
            log.scheduled_for_utc, profile.timezone, viewer.date_format
        ),
        viewer_local_time=format_utc_for_timezone(
            log.scheduled_for_utc, viewer.timezone, viewer.date_format
        ),
        status=log.status,
        confirmed_at_utc=ensure_utc(log.confirmed_at_utc) if log.confirmed_at_utc else None,
        confirmation_method=log.confirmation_method,
        alarm_dismissed_at_utc=ensure_utc(log.alarm_dismissed_at_utc) if log.alarm_dismissed_at_utc else None,
        escalation_level=log.escalation_level,
        caregiver_acknowledged_at_utc=(
            ensure_utc(log.caregiver_acknowledged_at_utc) if log.caregiver_acknowledged_at_utc else None
        ),
        resolution_notes=log.resolution_notes,
    )


def record_medicine_purchase(
    db: Session,
    med: Medicine,
    payload: PurchaseCreate,
    actor: User,
) -> InventoryOut:
    inv = db.scalar(select(MedicineInventory).where(MedicineInventory.medicine_id == med.id))
    if not inv:
        inv = MedicineInventory(medicine_id=med.id, elderly_id=med.elderly_id)
        db.add(inv)
        db.flush()

    inv.total_purchased += payload.quantity_added
    inv.remaining_quantity = inv.remaining_quantity + Decimal(payload.quantity_added)
    inv.latest_purchase_date = payload.purchase_date
    if payload.expiry_date:
        inv.expiry_date = payload.expiry_date
        inv.expiry_alert_sent = False
    if inv.remaining_quantity > Decimal(inv.refill_threshold):
        inv.low_stock_alert_sent = False
    inv.estimated_finish_date = compute_estimated_finish_date(db, med.id, inv.remaining_quantity)

    db.add(
        MedicinePurchase(
            inventory_id=inv.id,
            medicine_id=med.id,
            elderly_id=med.elderly_id,
            quantity_added=payload.quantity_added,
            strips_count=payload.strips_count,
            purchase_date=payload.purchase_date,
            expiry_date=payload.expiry_date,
            cost_amount=payload.cost_amount,
            currency_code=payload.currency_code,
            pharmacy_name=payload.pharmacy_name,
            recorded_by_user_id=actor.id,
        )
    )
    db.commit()
    db.refresh(inv)
    return serialize_inventory(inv, med.name)
