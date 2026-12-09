from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.ai.health_analyzer import evaluate_rule_alerts
from backend.database import get_db, utcnow
from backend.models.care_network import ElderlyProfile
from backend.models.monitoring import (
    CaregiverTask,
    EmergencyAlert,
    EmergencyContact,
    HealthReading,
    Notification,
)
from backend.models.user import User
from backend.schemas.monitoring import (
    AlertResolveRequest,
    CaregiverTaskCreate,
    CaregiverTaskOut,
    CaregiverTaskUpdate,
    EmergencyAlertOut,
    EmergencyContactCreate,
    EmergencyContactOut,
    HealthReadingCreate,
    HealthReadingOut,
    SOSCreate,
)
from backend.services.access_service import get_accessible_elderly_ids, verify_elderly_access
from backend.services.audit_service import log_audit_event
from backend.services.auth_service import decode_jwt, get_current_user, require_roles
from backend.services.notification_service import ws_manager
from backend.services.sos_service import acknowledge_alert, resolve_alert, trigger_sos_event
from backend.services.timezone_service import ensure_utc, format_utc_for_timezone

router = APIRouter(tags=["SOS, Caregiver Tasks, Health & Notifications"])


def _serialize_alert(alert: EmergencyAlert, profile: ElderlyProfile, viewer: User) -> EmergencyAlertOut:
    trig = ensure_utc(alert.triggered_at_utc)
    return EmergencyAlertOut(
        id=alert.id,
        elderly_id=alert.elderly_id,
        elderly_name=profile.full_name,
        device_id=alert.device_id,
        alert_type=alert.alert_type,
        trigger_source=alert.trigger_source,
        severity=alert.severity,
        status=alert.status,
        message=alert.message,
        triggered_at_utc=trig,
        elderly_local_time=format_utc_for_timezone(trig, profile.timezone, viewer.date_format),
        viewer_local_time=format_utc_for_timezone(trig, viewer.timezone, viewer.date_format),
        acknowledged_at_utc=ensure_utc(alert.acknowledged_at_utc) if alert.acknowledged_at_utc else None,
        resolved_at_utc=ensure_utc(alert.resolved_at_utc) if alert.resolved_at_utc else None,
        resolution_notes=alert.resolution_notes,
    )


# --- Emergency Contacts ---

@router.post("/emergency-contacts", response_model=EmergencyContactOut, status_code=status.HTTP_201_CREATED)
def add_emergency_contact(
    payload: EmergencyContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, payload.elderly_id)
    contact = EmergencyContact(**payload.model_dump())
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@router.get("/elderly-profiles/{elderly_id}/emergency-contacts", response_model=list[EmergencyContactOut])
def list_emergency_contacts(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id)
    return list(
        db.scalars(
            select(EmergencyContact)
            .where(EmergencyContact.elderly_id == elderly_id)
            .order_by(EmergencyContact.priority_order.asc())
        ).all()
    )


# --- Emergency SOS & Alerts ---

@router.post("/sos", response_model=EmergencyAlertOut, status_code=status.HTTP_201_CREATED)
def create_sos_alert(
    payload: SOSCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = verify_elderly_access(db, current_user, payload.elderly_id)
    alert = trigger_sos_event(
        db,
        elderly_id=profile.id,
        alert_type=payload.alert_type,
        trigger_source=payload.trigger_source,
        severity=payload.severity,
        message=payload.message or "Emergency SOS triggered.",
        actor_user_id=current_user.id,
    )
    log_audit_event(
        db,
        action="sos.trigger",
        resource_type="emergency_alert",
        user_id=current_user.id,
        resource_id=str(alert.id),
        request=request,
        details={"elderly_id": profile.id, "source": payload.trigger_source},
    )
    db.commit()
    return _serialize_alert(alert, profile, current_user)


@router.get("/elderly-profiles/{elderly_id}/emergency-alerts", response_model=list[EmergencyAlertOut])
def list_elderly_alerts(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = verify_elderly_access(db, current_user, elderly_id)
    alerts = list(
        db.scalars(
            select(EmergencyAlert)
            .where(EmergencyAlert.elderly_id == elderly_id)
            .order_by(EmergencyAlert.triggered_at_utc.desc())
        ).all()
    )
    return [_serialize_alert(a, profile, current_user) for a in alerts]


@router.get("/emergency-alerts/active", response_model=list[EmergencyAlertOut])
def list_active_alerts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ids = get_accessible_elderly_ids(db, current_user)
    if not ids:
        return []
    rows = db.execute(
        select(EmergencyAlert, ElderlyProfile)
        .join(ElderlyProfile, ElderlyProfile.id == EmergencyAlert.elderly_id)
        .where(
            EmergencyAlert.elderly_id.in_(ids),
            EmergencyAlert.status.in_(["active", "acknowledged"]),
        )
        .order_by(EmergencyAlert.triggered_at_utc.desc())
    ).all()
    return [_serialize_alert(a, ep, current_user) for a, ep in rows]


@router.post("/emergency-alerts/{alert_id}/acknowledge", response_model=EmergencyAlertOut)
def ack_emergency_alert(
    alert_id: int,
    current_user: User = Depends(
        require_roles("caregiver", "family", "guardian", "home_admin", "super_admin", "doctor")
    ),
    db: Session = Depends(get_db),
):
    alert = db.scalar(select(EmergencyAlert).where(EmergencyAlert.id == alert_id))
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency alert not found.")
    profile = verify_elderly_access(db, current_user, alert.elderly_id)
    updated = acknowledge_alert(db, alert, current_user)
    return _serialize_alert(updated, profile, current_user)


@router.post("/emergency-alerts/{alert_id}/resolve", response_model=EmergencyAlertOut)
def resolve_emergency_alert(
    alert_id: int,
    payload: AlertResolveRequest,
    current_user: User = Depends(
        require_roles("caregiver", "family", "guardian", "home_admin", "super_admin", "doctor")
    ),
    db: Session = Depends(get_db),
):
    alert = db.scalar(select(EmergencyAlert).where(EmergencyAlert.id == alert_id))
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency alert not found.")
    profile = verify_elderly_access(db, current_user, alert.elderly_id)
    updated = resolve_alert(db, alert, current_user, payload.resolution_notes)
    return _serialize_alert(updated, profile, current_user)


# --- Caregiver Tasks ---

@router.post("/caregiver-tasks", response_model=CaregiverTaskOut, status_code=status.HTTP_201_CREATED)
def create_caregiver_task(
    payload: CaregiverTaskCreate,
    current_user: User = Depends(require_roles("super_admin", "home_admin", "caregiver", "family", "guardian")),
    db: Session = Depends(get_db),
):
    profile = verify_elderly_access(db, current_user, payload.elderly_id)
    task = CaregiverTask(**payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return CaregiverTaskOut(
        id=task.id,
        elderly_id=task.elderly_id,
        elderly_name=profile.full_name,
        caregiver_user_id=task.caregiver_user_id,
        medication_log_id=task.medication_log_id,
        appointment_id=task.appointment_id,
        emergency_alert_id=task.emergency_alert_id,
        task_type=task.task_type,
        title=task.title,
        description=task.description,
        status=task.status,
        due_at_utc=task.due_at_utc,
        completed_at_utc=task.completed_at_utc,
        notes=task.notes,
        created_at=task.created_at,
    )


@router.get("/caregiver-tasks", response_model=list[CaregiverTaskOut])
def list_caregiver_tasks(
    status_filter: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles("caregiver", "home_admin", "super_admin", "family", "guardian")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(CaregiverTask, ElderlyProfile)
        .join(ElderlyProfile, ElderlyProfile.id == CaregiverTask.elderly_id)
        .order_by(CaregiverTask.created_at.desc())
    )
    if current_user.role.name == "caregiver":
        stmt = stmt.where(CaregiverTask.caregiver_user_id == current_user.id)
    else:
        ids = get_accessible_elderly_ids(db, current_user)
        if not ids:
            return []
        stmt = stmt.where(CaregiverTask.elderly_id.in_(ids))

    if status_filter:
        stmt = stmt.where(CaregiverTask.status == status_filter)

    rows = db.execute(stmt).all()
    return [
        CaregiverTaskOut(
            id=t.id,
            elderly_id=t.elderly_id,
            elderly_name=ep.full_name,
            caregiver_user_id=t.caregiver_user_id,
            medication_log_id=t.medication_log_id,
            appointment_id=t.appointment_id,
            emergency_alert_id=t.emergency_alert_id,
            task_type=t.task_type,
            title=t.title,
            description=t.description,
            status=t.status,
            due_at_utc=t.due_at_utc,
            completed_at_utc=t.completed_at_utc,
            notes=t.notes,
            created_at=t.created_at,
        )
        for t, ep in rows
    ]


@router.patch("/caregiver-tasks/{task_id}", response_model=CaregiverTaskOut)
def update_caregiver_task(
    task_id: int,
    payload: CaregiverTaskUpdate,
    current_user: User = Depends(require_roles("caregiver", "home_admin", "super_admin")),
    db: Session = Depends(get_db),
):
    task = db.scalar(select(CaregiverTask).where(CaregiverTask.id == task_id))
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    if current_user.role.name == "caregiver" and task.caregiver_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not assigned to this task.")
    profile = verify_elderly_access(db, current_user, task.elderly_id)
    task.status = payload.status
    if payload.notes is not None:
        task.notes = payload.notes
    if payload.status == "completed":
        task.completed_at_utc = utcnow()
    db.commit()
    db.refresh(task)
    return CaregiverTaskOut(
        id=task.id,
        elderly_id=task.elderly_id,
        elderly_name=profile.full_name,
        caregiver_user_id=task.caregiver_user_id,
        medication_log_id=task.medication_log_id,
        appointment_id=task.appointment_id,
        emergency_alert_id=task.emergency_alert_id,
        task_type=task.task_type,
        title=task.title,
        description=task.description,
        status=task.status,
        due_at_utc=task.due_at_utc,
        completed_at_utc=task.completed_at_utc,
        notes=task.notes,
        created_at=task.created_at,
    )


# --- Health Readings ---

@router.post("/health-readings", response_model=HealthReadingOut, status_code=status.HTTP_201_CREATED)
def add_health_reading(
    payload: HealthReadingCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, payload.elderly_id, permission_flag="can_view_vitals")
    alerts = evaluate_rule_alerts(
        float(payload.heart_rate_bpm) if payload.heart_rate_bpm is not None else None,
        float(payload.estimated_spo2_pct) if payload.estimated_spo2_pct is not None else None,
        float(payload.temperature_c) if payload.temperature_c is not None else None,
    )
    reading = HealthReading(
        elderly_id=payload.elderly_id,
        device_id=payload.device_id,
        heart_rate_bpm=payload.heart_rate_bpm,
        estimated_spo2_pct=payload.estimated_spo2_pct,
        temperature_c=payload.temperature_c,
        activity_level=payload.activity_level,
        step_count=payload.step_count,
        is_estimated=payload.is_estimated,
        is_anomalous=bool(alerts),
        source=payload.source,
        recorded_at_utc=utcnow(),
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)
    return HealthReadingOut(
        id=reading.id,
        elderly_id=reading.elderly_id,
        device_id=reading.device_id,
        heart_rate_bpm=reading.heart_rate_bpm,
        estimated_spo2_pct=reading.estimated_spo2_pct,
        temperature_c=reading.temperature_c,
        activity_level=reading.activity_level,
        step_count=reading.step_count,
        is_estimated=reading.is_estimated,
        is_anomalous=reading.is_anomalous,
        source=reading.source,
        recorded_at_utc=ensure_utc(reading.recorded_at_utc),
    )


@router.get("/elderly-profiles/{elderly_id}/health-readings", response_model=list[HealthReadingOut])
def list_health_readings(
    elderly_id: int,
    limit: int = Query(default=30, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id, permission_flag="can_view_vitals")
    readings = list(
        db.scalars(
            select(HealthReading)
            .where(HealthReading.elderly_id == elderly_id)
            .order_by(HealthReading.recorded_at_utc.desc())
            .limit(limit)
        ).all()
    )
    return [
        HealthReadingOut(
            id=r.id,
            elderly_id=r.elderly_id,
            device_id=r.device_id,
            heart_rate_bpm=r.heart_rate_bpm,
            estimated_spo2_pct=r.estimated_spo2_pct,
            temperature_c=r.temperature_c,
            activity_level=r.activity_level,
            step_count=r.step_count,
            is_estimated=r.is_estimated,
            is_anomalous=r.is_anomalous,
            source=r.source,
            recorded_at_utc=ensure_utc(r.recorded_at_utc),
        )
        for r in readings
    ]


# --- Notifications & WebSocket ---

@router.get("/notifications")
def list_my_notifications(
    unread_only: bool = False,
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.sent_at_utc.desc())
        .limit(limit)
    )
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    items = list(db.scalars(stmt).all())
    return [
        {
            "id": n.id,
            "elderly_id": n.elderly_id,
            "channel": n.channel,
            "category": n.category,
            "title": n.title,
            "body": n.body,
            "is_read": n.is_read,
            "sent_at_utc": ensure_utc(n.sent_at_utc).isoformat(),
            "viewer_local_time": format_utc_for_timezone(
                n.sent_at_utc, current_user.timezone, current_user.date_format
            ),
        }
        for n in items
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.scalar(
        select(Notification).where(
            Notification.id == notification_id, Notification.user_id == current_user.id
        )
    )
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    notif.read_at_utc = utcnow()
    db.commit()
    return {"message": "Notification marked as read."}


@router.websocket("/ws/alerts")
async def websocket_alerts(websocket: WebSocket, token: str = Query(...)):
    try:
        claims = decode_jwt(token, expected_type="access")
        user_id = int(claims["sub"])
    except Exception:
        await websocket.close(code=1008)
        return

    await ws_manager.connect(user_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(user_id, websocket)
