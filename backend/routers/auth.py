from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.models.user import Role, User
from backend.config import get_settings
from backend.schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    RoleOut,
    SendLoginCodeResponse,
    TokenResponse,
    UpdatePreferencesRequest,
    UserOut,
    VerifyLoginCodeRequest,
)
from backend.services.audit_service import log_audit_event
from backend.services.auth_service import (
    authenticate_user,
    create_login_verification_code,
    create_password_reset,
    decode_jwt,
    ensure_default_roles,
    get_current_user,
    issue_token_pair,
    register_user,
    reset_password_with_token,
    serialize_user,
    verify_login_verification_code,
)
from backend.services.notification_service import create_notification
from backend.services.timezone_service import format_utc_for_timezone
from backend.database import utcnow

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/roles", response_model=list[RoleOut])
def list_roles(db: Session = Depends(get_db)):
    """Return available platform roles."""
    ensure_default_roles(db)
    return db.scalars(select(Role).order_by(Role.id)).all()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Register a new AyuOrbit account and return JWT access/refresh tokens."""
    user = register_user(db, payload, request=request)
    return issue_token_pair(user)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Authenticate using email or phone number, record login alert, and dispatch SMTP email."""
    user = authenticate_user(db, payload.identifier, payload.password, request=request)
    local_time = format_utc_for_timezone(utcnow(), user.timezone, user.date_format)["formatted_datetime"]
    ip_addr = request.client.host if request.client else "unknown"
    notif = create_notification(
        db,
        user_id=user.id,
        channel="email",
        category="security_login",
        title="AyuOrbit Sign-In Alert",
        body=(
            f"Hello {user.full_name},\n\n"
            f"A sign-in to your AyuOrbit ({user.role.display_name}) account occurred at {local_time}.\n"
            f"IP Address: {ip_addr}\n\n"
            f"If this was not you, please reset your password immediately.\n"
            f"— AyuOrbit Security"
        ),
        metadata={"ip_address": ip_addr, "local_time": local_time},
    )
    db.commit()
    email_status = (notif.metadata_json or {}).get("provider_status", "skipped_unconfigured")
    return issue_token_pair(user, login_email_status=email_status)


@router.post("/send-login-code", response_model=SendLoginCodeResponse)
def send_login_verification_code(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Step 1 of 2-step email verification login: verify password and email a 6-digit OTP code."""
    user = authenticate_user(db, payload.identifier, payload.password, request=request)
    raw_code, masked = create_login_verification_code(db, user, request=request)
    local_time = format_utc_for_timezone(utcnow(), user.timezone, user.date_format)["formatted_datetime"]
    notif = create_notification(
        db,
        user_id=user.id,
        channel="email",
        category="login_verification_code",
        title=f"Your AyuOrbit Verification Code: {raw_code}",
        body=(
            f"Hello {user.full_name},\n\n"
            f"Your AyuOrbit 6-digit login verification code is: {raw_code}\n"
            f"This code expires in 10 minutes (requested at {local_time}).\n\n"
            f"If you did not try to sign in, ignore this email.\n— AyuOrbit Security"
        ),
    )
    db.commit()
    email_status = (notif.metadata_json or {}).get("provider_status", "skipped_unconfigured")
    settings = get_settings()
    preview = raw_code if (settings.APP_ENV == "development" and not settings.SMTP_HOST) else None
    msg = (
        f"6-digit verification code sent to {masked}."
        if email_status == "sent"
        else f"Verification code generated for {masked} (SMTP status: {email_status})."
    )
    return SendLoginCodeResponse(
        message=msg,
        email_masked=masked,
        email_status=email_status,
        dev_code_preview=preview,
    )


@router.post("/verify-login-code", response_model=TokenResponse)
def verify_login_code(
    payload: VerifyLoginCodeRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Step 2 of 2-step email verification login: verify 6-digit OTP and issue JWT tokens."""
    user = verify_login_verification_code(db, payload.identifier, payload.code, request=request)
    return issue_token_pair(user, login_email_status="verified_otp")


@router.post("/test-email")
def send_test_email(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Send a test email to the authenticated user's email address via configured SMTP."""
    local_time = format_utc_for_timezone(utcnow(), current_user.timezone, current_user.date_format)["formatted_datetime"]
    notif = create_notification(
        db,
        user_id=current_user.id,
        channel="email",
        category="test_email",
        title="AyuOrbit Email Test Successful",
        body=(
            f"Hello {current_user.full_name},\n\n"
            f"Your AyuOrbit email delivery is working! Sent at {local_time}.\n"
            f"— AyuOrbit Platform"
        ),
    )
    db.commit()
    status_val = (notif.metadata_json or {}).get("provider_status", "skipped_unconfigured")
    return {"email": current_user.email, "status": status_val}


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
):
    """Issue a new access/refresh token pair from a valid refresh token."""
    claims = decode_jwt(payload.refresh_token, expected_type="refresh")
    user_id = int(claims["sub"])
    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account inactive or not found.",
        )
    return issue_token_pair(user)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Issue a single-use password reset token."""
    return create_password_reset(db, payload.email, request=request)


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Reset user password using a valid reset token."""
    reset_password_with_token(db, payload.token, payload.new_password, request=request)
    return {"message": "Password has been reset successfully."}


@router.post("/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record explicit logout event in audit log."""
    log_audit_event(
        db,
        action="user.logout",
        resource_type="user",
        user_id=current_user.id,
        resource_id=str(current_user.id),
        request=request,
    )
    db.commit()
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    """Return currently authenticated user profile."""
    return serialize_user(current_user)


@router.patch("/me/preferences", response_model=UserOut)
def update_my_preferences(
    payload: UpdatePreferencesRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update authenticated user's language, country, timezone, date format, and currency."""
    updates = payload.model_dump(exclude_none=True)
    for field, value in updates.items():
        setattr(current_user, field, value)

    if updates:
        log_audit_event(
            db,
            action="user.preferences_updated",
            resource_type="user",
            user_id=current_user.id,
            resource_id=str(current_user.id),
            request=request,
            details=updates,
        )
        db.commit()
        db.refresh(current_user)

    return serialize_user(current_user)
