import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable, Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from backend.config import get_settings
from backend.database import get_db, utcnow
from backend.models.user import EmailVerificationCode, PasswordResetToken, Role, User
from backend.schemas.auth import (
    ForgotPasswordResponse,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from backend.services.audit_service import log_audit_event

bearer_scheme = HTTPBearer(auto_error=False)

DEFAULT_ROLES = [
    ("super_admin", "Super Administrator", "Full platform administration and governance"),
    ("home_admin", "Old Age Home Administrator", "Facility, room, resident, and caregiver management"),
    ("elderly", "Elderly Person", "Personal healthcare, medicine confirmation, voice assistant, SOS"),
    ("family", "Family Member", "Remote family monitoring and care coordination"),
    ("guardian", "Guardian", "Authorized legal guardian and emergency escalation contact"),
    ("caregiver", "Caregiver", "Daily care tasks, medication follow-ups, and emergency response"),
    ("doctor", "Doctor", "Clinical records, prescriptions, and appointment oversight"),
]


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def ensure_default_roles(db: Session) -> None:
    """Seed the 7 core RBAC roles if missing."""
    existing = {r.name for r in db.scalars(select(Role)).all()}
    added = False
    for name, display_name, description in DEFAULT_ROLES:
        if name not in existing:
            db.add(Role(name=name, display_name=display_name, description=description))
            added = True
    if added:
        db.commit()


def serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        role_id=user.role_id,
        role_name=user.role.name,
        role_display_name=user.role.display_name,
        full_name=user.full_name,
        email=user.email,
        phone_country_code=user.phone_country_code,
        phone_number=user.phone_number,
        preferred_language=user.preferred_language,
        country_code=user.country_code,
        timezone=user.timezone,
        date_format=user.date_format,
        currency_code=user.currency_code,
        profile_photo_url=user.profile_photo_url,
        is_active=user.is_active,
        is_verified=user.is_verified,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


def _build_jwt(user: User, token_type: str, expires_delta: timedelta) -> str:
    settings = get_settings()
    now = utcnow()
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role.name,
        "type": token_type,
        "jti": secrets.token_hex(12),
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def issue_token_pair(user: User, login_email_status: Optional[str] = None) -> TokenResponse:
    settings = get_settings()
    access_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    refresh_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    return TokenResponse(
        access_token=_build_jwt(user, "access", access_delta),
        refresh_token=_build_jwt(user, "refresh", refresh_delta),
        expires_in=int(access_delta.total_seconds()),
        user=serialize_user(user),
        login_email_status=login_email_status,
    )


def decode_jwt(token: str, expected_type: str = "access") -> dict:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    if payload.get("type") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token type; expected {expected_type}.",
        )
    return payload


def register_user(db: Session, payload: RegisterRequest, request: Optional[Request] = None) -> User:
    ensure_default_roles(db)
    normalized_email = payload.email.strip().lower()

    existing_email = db.scalar(select(User).where(User.email == normalized_email))
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    existing_phone = db.scalar(
        select(User).where(
            User.phone_country_code == payload.phone_country_code,
            User.phone_number == payload.phone_number,
        )
    )
    if existing_phone:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists.",
        )

    role = db.scalar(select(Role).where(Role.name == payload.role_name))
    if not role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown role: {payload.role_name}",
        )

    user = User(
        role_id=role.id,
        full_name=payload.full_name.strip(),
        email=normalized_email,
        phone_country_code=payload.phone_country_code,
        phone_number=payload.phone_number,
        password_hash=hash_password(payload.password),
        preferred_language=payload.preferred_language,
        country_code=payload.country_code,
        timezone=payload.timezone,
        date_format=payload.date_format,
        currency_code=payload.currency_code,
        is_active=True,
        is_verified=False,
    )
    db.add(user)
    db.flush()

    log_audit_event(
        db,
        action="user.register",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        request=request,
        details={"role": role.name, "country": user.country_code, "timezone": user.timezone},
    )
    db.commit()
    db.refresh(user)
    return db.scalar(select(User).options(joinedload(User.role)).where(User.id == user.id))


def authenticate_user(
    db: Session,
    identifier: str,
    password: str,
    request: Optional[Request] = None,
) -> User:
    ident = identifier.strip()
    ident_lower = ident.lower()
    digits_only = "".join(ch for ch in ident if ch.isdigit())

    filters = [User.email == ident_lower]
    if digits_only:
        filters.append(User.phone_number == digits_only)

    user = db.scalar(select(User).options(joinedload(User.role)).where(or_(*filters)))
    if not user or not verify_password(password, user.password_hash):
        log_audit_event(
            db,
            action="user.login_failed",
            resource_type="user",
            user_id=user.id if user else None,
            request=request,
            details={"identifier": ident_lower},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/phone or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is currently deactivated.",
        )

    user.last_login_at = utcnow()
    log_audit_event(
        db,
        action="user.login",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        request=request,
        details={"role": user.role.name},
    )
    db.commit()
    db.refresh(user)
    return db.scalar(select(User).options(joinedload(User.role)).where(User.id == user.id))


def create_login_verification_code(
    db: Session,
    user: User,
    request: Optional[Request] = None,
) -> tuple[str, str]:
    """Generate a single-use 6-digit email verification code valid for 10 minutes."""
    raw_code = f"{100000 + secrets.randbelow(900000)}"
    code_hash = hashlib.sha256(raw_code.encode("utf-8")).hexdigest()
    entry = EmailVerificationCode(
        user_id=user.id,
        code_hash=code_hash,
        expires_at=utcnow() + timedelta(minutes=10),
    )
    db.add(entry)
    log_audit_event(
        db,
        action="user.login_code_issued",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        request=request,
    )
    db.commit()
    local_part, _, domain_part = user.email.partition("@")
    masked = f"{local_part[:2]}***@{domain_part}" if len(local_part) > 2 else f"***@{domain_part}"
    return raw_code, masked


def verify_login_verification_code(
    db: Session,
    identifier: str,
    code: str,
    request: Optional[Request] = None,
) -> User:
    """Validate 6-digit OTP code and return the authenticated user."""
    ident = identifier.strip()
    ident_lower = ident.lower()
    digits_only = "".join(ch for ch in ident if ch.isdigit())
    filters = [User.email == ident_lower]
    if digits_only:
        filters.append(User.phone_number == digits_only)

    user = db.scalar(select(User).options(joinedload(User.role)).where(or_(*filters)))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user or code.")

    code_hash = hashlib.sha256(code.strip().encode("utf-8")).hexdigest()
    entry = db.scalar(
        select(EmailVerificationCode)
        .where(
            EmailVerificationCode.user_id == user.id,
            EmailVerificationCode.code_hash == code_hash,
            EmailVerificationCode.used_at.is_(None),
        )
        .order_by(EmailVerificationCode.id.desc())
    )
    if not entry:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification code.")

    exp = entry.expires_at if entry.expires_at.tzinfo else entry.expires_at.replace(tzinfo=timezone.utc)
    if exp < utcnow():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification code has expired.")

    entry.used_at = utcnow()
    user.is_verified = True
    user.last_login_at = utcnow()
    log_audit_event(
        db,
        action="user.login_otp_verified",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        request=request,
    )
    db.commit()
    return db.scalar(select(User).options(joinedload(User.role)).where(User.id == user.id))


def create_password_reset(
    db: Session,
    email: str,
    request: Optional[Request] = None,
) -> ForgotPasswordResponse:
    settings = get_settings()
    normalized = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized))
    generic_msg = (
        "If an account matches that email address, password reset instructions have been issued."
    )
    if not user or not user.is_active:
        return ForgotPasswordResponse(message=generic_msg)

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = utcnow() + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES)

    reset_entry = PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(reset_entry)
    log_audit_event(
        db,
        action="user.password_reset_requested",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        request=request,
    )
    db.commit()

    # In development without SMTP configured, return preview token so demo & local tests can complete reset.
    preview = raw_token if (settings.APP_ENV == "development" and not settings.SMTP_HOST) else None
    return ForgotPasswordResponse(message=generic_msg, reset_token_preview=preview)


def reset_password_with_token(
    db: Session,
    raw_token: str,
    new_password: str,
    request: Optional[Request] = None,
) -> None:
    token_hash = hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()
    reset_entry = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )
    if not reset_entry or reset_entry.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used password reset token.",
        )

    expires_at = reset_entry.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token has expired.",
        )

    user = db.scalar(select(User).where(User.id == reset_entry.user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.password_hash = hash_password(new_password)
    reset_entry.used_at = utcnow()
    log_audit_event(
        db,
        action="user.password_reset_completed",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        request=request,
    )
    db.commit()


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )
    payload = decode_jwt(credentials.credentials, expected_type="access")
    user_id = int(payload["sub"])
    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user is inactive or no longer exists.",
        )
    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Dependency enforcing role-based access control."""
    allowed_set = set(allowed_roles)

    def _role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.name not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return current_user

    return _role_checker
