from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.ai.health_analyzer import analyze_health_trends
from backend.ai.voice_assistant import process_voice_query
from backend.database import get_db
from backend.iot.mqtt_bridge import process_iot_telemetry
from backend.models.monitoring import DeviceEvent, SensorDevice
from backend.models.user import User
from backend.schemas.monitoring import (
    IoTTelemetryIngest,
    SensorDeviceCreate,
    SensorDeviceOut,
    VoiceQueryRequest,
    VoiceQueryResponse,
)
from backend.services.access_service import get_accessible_elderly_ids, verify_elderly_access
from backend.services.auth_service import get_current_user, require_roles

router = APIRouter(tags=["IoT Smart Home & AI Assistant"])


@router.post("/iot/devices", response_model=SensorDeviceOut, status_code=status.HTTP_201_CREATED)
def register_sensor_device(
    payload: SensorDeviceCreate,
    current_user: User = Depends(
        require_roles("super_admin", "home_admin", "family", "guardian", "caregiver")
    ),
    db: Session = Depends(get_db),
):
    if payload.elderly_id is not None:
        verify_elderly_access(db, current_user, payload.elderly_id)
    existing = db.scalar(select(SensorDevice).where(SensorDevice.device_uid == payload.device_uid))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Device UID already registered.")

    device = SensorDevice(
        device_uid=payload.device_uid,
        elderly_id=payload.elderly_id,
        facility_id=payload.facility_id,
        room_id=payload.room_id,
        device_name=payload.device_name,
        device_type=payload.device_type,
        mqtt_topic=payload.mqtt_topic or f"ayuorbit/devices/{payload.device_uid}/telemetry",
        firmware_version=payload.firmware_version,
        status="offline",
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


@router.get("/iot/devices", response_model=list[SensorDeviceOut])
def list_sensor_devices(
    elderly_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(SensorDevice).order_by(SensorDevice.id.asc())
    if elderly_id is not None:
        verify_elderly_access(db, current_user, elderly_id)
        stmt = stmt.where(SensorDevice.elderly_id == elderly_id)
    elif current_user.role.name != "super_admin":
        ids = get_accessible_elderly_ids(db, current_user)
        if not ids:
            return []
        stmt = stmt.where(SensorDevice.elderly_id.in_(ids))
    return list(db.scalars(stmt).all())


@router.get("/iot/devices/{device_id}/events")
def list_device_events(
    device_id: int,
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = db.scalar(select(SensorDevice).where(SensorDevice.id == device_id))
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found.")
    if device.elderly_id is not None:
        verify_elderly_access(db, current_user, device.elderly_id)
    events = list(
        db.scalars(
            select(DeviceEvent)
            .where(DeviceEvent.device_id == device_id)
            .order_by(DeviceEvent.occurred_at_utc.desc())
            .limit(limit)
        ).all()
    )
    return [
        {
            "id": e.id,
            "device_id": e.device_id,
            "event_type": e.event_type,
            "severity": e.severity,
            "payload": e.payload_json,
            "occurred_at_utc": e.occurred_at_utc.isoformat(),
        }
        for e in events
    ]


@router.post("/iot/ingest")
def ingest_iot_telemetry(
    payload: IoTTelemetryIngest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ingest ESP32/MQTT telemetry or smart-home sensor event (supports hardware & simulation)."""
    device = db.scalar(select(SensorDevice).where(SensorDevice.device_uid == payload.device_uid))
    if device and device.elderly_id is not None:
        verify_elderly_access(db, current_user, device.elderly_id)
    return process_iot_telemetry(db, payload)


@router.get("/ai/elderly-profiles/{elderly_id}/health-trends")
def get_health_trends(
    elderly_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, elderly_id, permission_flag="can_view_vitals")
    return analyze_health_trends(db, elderly_id)


@router.post("/ai/voice-query", response_model=VoiceQueryResponse)
def query_voice_assistant(
    payload: VoiceQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_elderly_access(db, current_user, payload.elderly_id)
    return process_voice_query(
        db, elderly_id=payload.elderly_id, query_text=payload.query_text, language=payload.language
    )
