import asyncio
import smtplib
from collections import defaultdict
from email.message import EmailMessage
from typing import Any, Optional

from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import utcnow
from backend.models.care_network import (
    CaregiverAssignment,
    FamilyAccessPermission,
    FamilyMember,
)
from backend.models.monitoring import Notification
from backend.models.user import User


class WebSocketManager:
    """Manages active WebSocket connections keyed by user_id."""

    def __init__(self) -> None:
        self._connections: dict[int, list[WebSocket]] = defaultdict(list)

    async def connect(self, user_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[user_id].append(websocket)

    def disconnect(self, user_id: int, websocket: WebSocket) -> None:
        conns = self._connections.get(user_id, [])
        if websocket in conns:
            conns.remove(websocket)
        if not conns and user_id in self._connections:
            del self._connections[user_id]

    async def send_to_user(self, user_id: int, payload: dict[str, Any]) -> None:
        conns = list(self._connections.get(user_id, []))
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(user_id, ws)

    async def broadcast_to_users(self, user_ids: list[int], payload: dict[str, Any]) -> None:
        for uid in set(user_ids):
            await self.send_to_user(uid, payload)


ws_manager = WebSocketManager()


def schedule_ws_broadcast(user_ids: list[int], payload: dict[str, Any]) -> None:
    """Safely schedule a WebSocket broadcast if an asyncio loop is active."""
    if not user_ids:
        return
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(ws_manager.broadcast_to_users(user_ids, payload))
    except RuntimeError:
        pass


def _send_email_if_configured(to_email: str, subject: str, body: str) -> str:
    settings = get_settings()
    if not settings.SMTP_HOST or not to_email:
        return "skipped_unconfigured"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
    msg["To"] = to_email
    msg.set_content(body)
    try:
        if settings.SMTP_PORT == 465:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as server:
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
        return "sent"
    except Exception as exc:
        return f"failed:{type(exc).__name__}"


def _dispatch_optional_provider(channel: str, user: User, title: str, body: str) -> str:
    """Configurable adapter hook for FCM, Email, SMS, and Voice Call providers."""
    settings = get_settings()
    if channel == "email":
        return _send_email_if_configured(user.email, title, body)
    if channel == "fcm":
        key = getattr(settings, "FCM_SERVER_KEY", "") if hasattr(settings, "FCM_SERVER_KEY") else ""
        return "queued" if key else "skipped_unconfigured"
    if channel == "sms":
        provider = getattr(settings, "SMS_PROVIDER", "none") if hasattr(settings, "SMS_PROVIDER") else "none"
        return "queued" if provider and provider != "none" else "skipped_unconfigured"
    if channel == "voice_call":
        provider = getattr(settings, "VOICE_CALL_PROVIDER", "none") if hasattr(settings, "VOICE_CALL_PROVIDER") else "none"
        return "queued" if provider and provider != "none" else "skipped_unconfigured"
    return "in_app"


def create_notification(
    db: Session,
    *,
    user_id: int,
    category: str,
    title: str,
    body: str,
    elderly_id: Optional[int] = None,
    channel: str = "in_app",
    metadata: Optional[dict[str, Any]] = None,
) -> Notification:
    user = db.scalar(select(User).where(User.id == user_id))
    provider_status = "in_app"
    if user and channel != "in_app":
        provider_status = _dispatch_optional_provider(channel, user, title, body)

    meta = dict(metadata or {})
    meta["provider_status"] = provider_status

    notif = Notification(
        user_id=user_id,
        elderly_id=elderly_id,
        channel=channel,
        category=category,
        title=title,
        body=body,
        metadata_json=meta,
        is_read=False,
        sent_at_utc=utcnow(),
    )
    db.add(notif)
    db.flush()
    return notif


def get_family_sos_or_med_recipient_ids(
    db: Session, elderly_id: int, *, sos_only: bool = False
) -> list[int]:
    stmt = (
        select(FamilyMember.user_id)
        .join(FamilyAccessPermission, FamilyAccessPermission.family_member_id == FamilyMember.id)
        .where(
            FamilyMember.elderly_id == elderly_id,
            FamilyAccessPermission.revoked_at.is_(None),
        )
    )
    if sos_only:
        stmt = stmt.where(FamilyAccessPermission.can_receive_sos.is_(True))
    else:
        stmt = stmt.where(FamilyAccessPermission.can_view_medications.is_(True))
    return list(db.scalars(stmt).all())


def get_assigned_caregiver_ids(db: Session, elderly_id: int) -> list[int]:
    return list(
        db.scalars(
            select(CaregiverAssignment.caregiver_user_id).where(
                CaregiverAssignment.elderly_id == elderly_id,
                CaregiverAssignment.is_active.is_(True),
            )
        ).all()
    )
