from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import utcnow
from backend.models.care_network import ElderlyProfile
from backend.models.clinical import Appointment
from backend.services.notification_service import (
    create_notification,
    get_assigned_caregiver_ids,
    get_family_sos_or_med_recipient_ids,
    schedule_ws_broadcast,
)
from backend.services.timezone_service import ensure_utc, format_utc_for_timezone


def process_appointment_reminders(db: Session, now_override: Optional[datetime] = None) -> int:
    """Send automatic reminders (in-app + email + WebSocket) 24h before scheduled appointments."""
    now = ensure_utc(now_override or utcnow())
    horizon = now + timedelta(hours=24)
    rows = db.execute(
        select(Appointment, ElderlyProfile)
        .join(ElderlyProfile, ElderlyProfile.id == Appointment.elderly_id)
        .where(
            Appointment.status == "scheduled",
            Appointment.reminder_sent.is_(False),
            Appointment.appointment_at_utc >= now,
            Appointment.appointment_at_utc <= horizon,
        )
    ).all()

    sent_count = 0
    ws_batches: list[tuple[list[int], dict]] = []
    for appt, profile in rows:
        appt.reminder_sent = True
        sent_count += 1
        local_dt = format_utc_for_timezone(appt.appointment_at_utc, profile.timezone)["formatted_datetime"]
        recipients = set(
            get_family_sos_or_med_recipient_ids(db, profile.id, sos_only=False)
            + get_assigned_caregiver_ids(db, profile.id)
        )
        if profile.user_id:
            recipients.add(profile.user_id)

        for uid in recipients:
            create_notification(
                db,
                user_id=uid,
                elderly_id=profile.id,
                channel="email",
                category="appointment_reminder",
                title=f"Doctor Appointment Reminder: {profile.full_name}",
                body=f"Upcoming visit with {appt.doctor_name} at {appt.hospital_name} on {local_dt} ({appt.reason}).",
                metadata={"appointment_id": appt.id},
            )
        ws_batches.append((
            list(recipients),
            {
                "event": "appointment_reminder",
                "appointment_id": appt.id,
                "elderly_name": profile.full_name,
                "doctor_name": appt.doctor_name,
                "hospital_name": appt.hospital_name,
                "scheduled_local": local_dt,
            },
        ))

    if sent_count:
        db.commit()
        for uids, payload in ws_batches:
            schedule_ws_broadcast(uids, payload)
    return sent_count
