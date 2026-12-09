import json
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.ai.health_analyzer import evaluate_rule_alerts
from backend.database import SessionLocal, utcnow
from backend.models.monitoring import DeviceEvent, HealthReading, SensorDevice
from backend.schemas.monitoring import IoTTelemetryIngest
from backend.services.notification_service import (
    create_notification,
    get_assigned_caregiver_ids,
    get_family_sos_or_med_recipient_ids,
)
from backend.services.sos_service import trigger_sos_event


def process_iot_telemetry(db: Session, payload: IoTTelemetryIngest) -> dict[str, Any]:
    """Process ESP32 MQTT or HTTP telemetry payload safely."""
    device = db.scalar(select(SensorDevice).where(SensorDevice.device_uid == payload.device_uid))
    if not device:
        device = SensorDevice(
            device_uid=payload.device_uid,
            device_name=f"Auto-Registered ({payload.device_uid})",
            device_type="esp32_smart_home",
            status="online",
            last_seen_at_utc=utcnow(),
        )
        db.add(device)
        db.flush()
    else:
        device.status = "online"
        device.last_seen_at_utc = utcnow()

    severity = "info"
    if payload.event_type in ("physical_sos_button", "experimental_fall_alert"):
        severity = "critical"
    elif payload.event_type == "door_opened":
        severity = "warning"

    event = DeviceEvent(
        device_id=device.id,
        elderly_id=device.elderly_id,
        event_type=payload.event_type,
        payload_json=payload.model_dump(exclude_none=True),
        severity=severity,
        occurred_at_utc=utcnow(),
    )
    db.add(event)
    db.flush()

    result: dict[str, Any] = {
        "device_uid": device.device_uid,
        "device_status": device.status,
        "event_id": event.id,
        "event_type": payload.event_type,
    }

    if device.elderly_id:
        if payload.event_type == "vitals":
            rule_alerts = evaluate_rule_alerts(
                payload.heart_rate_bpm, payload.estimated_spo2_pct, payload.temperature_c
            )
            reading = HealthReading(
                elderly_id=device.elderly_id,
                device_id=device.id,
                heart_rate_bpm=(
                    Decimal(str(payload.heart_rate_bpm)) if payload.heart_rate_bpm is not None else None
                ),
                estimated_spo2_pct=(
                    Decimal(str(payload.estimated_spo2_pct))
                    if payload.estimated_spo2_pct is not None
                    else None
                ),
                temperature_c=(
                    Decimal(str(payload.temperature_c)) if payload.temperature_c is not None else None
                ),
                activity_level=payload.activity_level,
                step_count=payload.step_count,
                is_estimated=True,
                is_anomalous=bool(rule_alerts),
                source="esp32_mqtt",
                recorded_at_utc=utcnow(),
            )
            db.add(reading)
            db.flush()
            result["reading_id"] = reading.id
            result["rule_alerts"] = rule_alerts

            if rule_alerts:
                recipients = get_family_sos_or_med_recipient_ids(db, device.elderly_id) + get_assigned_caregiver_ids(db, device.elderly_id)
                for uid in set(recipients):
                    create_notification(
                        db,
                        user_id=uid,
                        elderly_id=device.elderly_id,
                        category="health_threshold_alert",
                        title="Wellness Reading Threshold Alert",
                        body="; ".join(rule_alerts) + " (Estimated sensor reading, not a diagnosis.)",
                    )

        elif payload.event_type == "physical_sos_button":
            alert = trigger_sos_event(
                db,
                elderly_id=device.elderly_id,
                alert_type="physical_sos_button",
                trigger_source="esp32_button",
                severity="critical",
                message="Physical ESP32 SOS button pressed.",
                device_id=device.id,
            )
            result["emergency_alert_id"] = alert.id

        elif payload.event_type == "experimental_fall_alert":
            alert = trigger_sos_event(
                db,
                elderly_id=device.elderly_id,
                alert_type="experimental_fall_detection",
                trigger_source="mpu6050_experimental",
                severity="high",
                message="Experimental MPU6050 sudden impact/tilt detected. Verify resident safety immediately.",
                device_id=device.id,
            )
            result["emergency_alert_id"] = alert.id

        elif payload.event_type == "door_opened":
            recipients = get_family_sos_or_med_recipient_ids(db, device.elderly_id) + get_assigned_caregiver_ids(db, device.elderly_id)
            for uid in set(recipients):
                create_notification(
                    db,
                    user_id=uid,
                    elderly_id=device.elderly_id,
                    category="smart_home_door",
                    title="Smart Home Door Alert",
                    body=f"Door sensor triggered on {device.device_name}.",
                )

    db.commit()
    return result


class AyuMQTTBridge:
    """Optional Paho-MQTT client for live ESP32 hardware telemetry."""

    def __init__(self) -> None:
        self._client: Optional[Any] = None

    def start(self, broker_host: str, broker_port: int, topic_prefix: str, username: str = "", password: str = "") -> None:
        try:
            import paho.mqtt.client as mqtt

            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            if username:
                client.username_pw_set(username, password)

            def on_connect(cli, _userdata, _flags, reason_code, _properties=None):
                if reason_code == 0:
                    cli.subscribe(f"{topic_prefix}/devices/+/telemetry")
                    cli.subscribe(f"{topic_prefix}/devices/+/events")

            def on_message(_cli, _userdata, msg):
                try:
                    data = json.loads(msg.payload.decode("utf-8"))
                    ingest = IoTTelemetryIngest(**data)
                    db = SessionLocal()
                    try:
                        process_iot_telemetry(db, ingest)
                    finally:
                        db.close()
                except Exception:
                    pass

            client.on_connect = on_connect
            client.on_message = on_message
            client.connect_async(broker_host, broker_port, keepalive=60)
            client.loop_start()
            self._client = client
        except Exception:
            self._client = None

    def stop(self) -> None:
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None


mqtt_bridge = AyuMQTTBridge()
