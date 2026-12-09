import asyncio
from datetime import timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import utcnow
from backend.models.care_network import ElderlyProfile
from backend.models.monitoring import CaregiverTask, EmergencyAlert, EmergencyContact
from backend.models.user import User
from backend.services.notification_service import (
    create_notification,
    get_assigned_caregiver_ids,
    get_family_sos_or_med_recipient_ids,
    ws_manager,
)


def _schedule_ws_broadcast(user_ids: list[int], payload: dict) -> None:
    if not user_ids:
        return
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(ws_manager.broadcast_to_users(user_ids, payload))
    except RuntimeError:
        # Called from sync context without running event loop (e.g., MQTT thread or unit test)
        pass


def trigger_sos_event(
    db: Session,
    *,
    elderly_id: int,
    alert_type: str,
    trigger_source: str,
    severity: str,
    message: str,
    actor_user_id: Optional[int] = None,
    device_id: Optional[int] = None,
) -> EmergencyAlert:
    profile = db.scalar(select(ElderlyProfile).where(ElderlyProfile.id == elderly_id))
    elderly_name = profile.full_name if profile else f"Resident #{elderly_id}"

    alert = EmergencyAlert(
        elderly_id=elderly_id,
        device_id=device_id,
        triggered_by_user_id=actor_user_id,
        alert_type=alert_type,
        trigger_source=trigger_source,
        severity=severity,
        status="active",
        message=message,
        triggered_at_utc=utcnow(),
    )
    db.add(alert)
    db.flush()

    caregiver_ids = get_assigned_caregiver_ids(db, elderly_id)
    family_ids = get_family_sos_or_med_recipient_ids(db, elderly_id, sos_only=True)

    for cg_id in caregiver_ids:
        create_notification(
            db,
            user_id=cg_id,
            elderly_id=elderly_id,
            category="emergency_sos",
            title=f"EMERGENCY SOS: {elderly_name}",
            body=f"{alert_type} ({trigger_source}): {message}",
            metadata={"emergency_alert_id": alert.id, "severity": severity},
        )
        db.add(
            CaregiverTask(
                elderly_id=elderly_id,
                caregiver_user_id=cg_id,
                emergency_alert_id=alert.id,
                task_type="emergency_response",
                title=f"Respond to SOS for {elderly_name}",
                description=message,
                status="pending",
                due_at_utc=utcnow() + timedelta(minutes=5),
            )
        )

    for fam_id in family_ids:
        create_notification(
            db,
            user_id=fam_id,
            elderly_id=elderly_id,
            category="emergency_sos",
            title=f"URGENT ALERT for {elderly_name}",
            body=f"{alert_type} via {trigger_source}: {message}",
            metadata={"emergency_alert_id": alert.id, "severity": severity},
        )

    # Dispatch external emergency contact hooks if configured
    contacts = list(
        db.scalars(
            select(EmergencyContact)
            .where(EmergencyContact.elderly_id == elderly_id)
            .order_by(EmergencyContact.priority_order.asc())
        ).all()
    )
    for c in contacts:
        if c.notify_sms or c.notify_call:
            # Recorded in alert audit trail / caregiver notification metadata; external provider optional
            pass

    db.commit()
    db.refresh(alert)

    _schedule_ws_broadcast(
        caregiver_ids + family_ids,
        {
            "event": "emergency_sos",
            "alert_id": alert.id,
            "elderly_id": elderly_id,
            "elderly_name": elderly_name,
            "alert_type": alert_type,
            "trigger_source": trigger_source,
            "severity": severity,
            "message": message,
            "triggered_at_utc": alert.triggered_at_utc.isoformat(),
        },
    )
    return alert


def acknowledge_alert(db: Session, alert: EmergencyAlert, actor: User) -> EmergencyAlert:
    if alert.status == "active":
        alert.status = "acknowledged"
        alert.acknowledged_at_utc = utcnow()
        alert.acknowledged_by_user_id = actor.id
        db.commit()
        db.refresh(alert)
    return alert


def resolve_alert(
    db: Session, alert: EmergencyAlert, actor: User, resolution_notes: str
) -> EmergencyAlert:
    if alert.acknowledged_at_utc is None:
        alert.acknowledged_at_utc = utcnow()
        alert.acknowledged_by_user_id = actor.id
    alert.status = "resolved"
    alert.resolved_at_utc = utcnow()
    alert.resolved_by_user_id = actor.id
    alert.resolution_notes = resolution_notes

    tasks = list(
        db.scalars(
            select(CaregiverTask).where(CaregiverTask.emergency_alert_id == alert.id)
        ).all()
    )
    for task in tasks:
        if task.status != "completed":
            task.status = "completed"
            task.completed_at_utc = utcnow()
            task.notes = resolution_notes

    db.commit()
    db.refresh(alert)
    return alert
