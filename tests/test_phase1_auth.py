import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.models.user import Role, User
from backend.services.auth_service import ensure_default_roles, hash_password


@pytest.fixture()
def test_client(tmp_path: Path):
    db_file = tmp_path / "test_phase1.db"
    test_url = f"sqlite:///{db_file}"
    engine = create_engine(test_url, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    try:
        ensure_default_roles(db)
        super_role = db.scalar(select(Role).where(Role.name == "super_admin"))
        admin_user = User(
            role_id=super_role.id,
            full_name="Test Super Admin",
            email="admin@test.ayuorbit",
            phone_country_code="+91",
            phone_number="9999900001",
            password_hash=hash_password("AdminPass123"),
            preferred_language="en",
            country_code="IN",
            timezone="Asia/Kolkata",
            date_format="DD/MM/YYYY",
            currency_code="INR",
            is_active=True,
            is_verified=True,
        )
        db.add(admin_user)
        db.commit()
    finally:
        db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    engine.dispose()


def test_health_and_frontend_pages(test_client: TestClient):
    res = test_client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["app"] == "AyuOrbit"
    assert data["database"] == "ok"

    for path in [
        "/index.html",
        "/login.html",
        "/register.html",
        "/forgot-password.html",
        "/assets/i18n/en.json",
        "/assets/i18n/te.json",
        "/assets/i18n/hi.json",
    ]:
        page = test_client.get(path)
        assert page.status_code == 200, f"Expected 200 for {path}"


def test_global_config_and_dual_timezone(test_client: TestClient):
    cfg = test_client.get("/api/v1/global/config")
    assert cfg.status_code == 200
    langs = {l["code"] for l in cfg.json()["languages"]}
    assert {"en", "te", "hi"}.issubset(langs)

    # 02:30 UTC == 08:00 AM IST (India) == 09:30 PM EST (New York, Dec 9)
    dual = test_client.get(
        "/api/v1/global/dual-time",
        params={
            "elderly_tz": "Asia/Kolkata",
            "viewer_tz": "America/New_York",
            "utc_timestamp": "2026-12-09T02:30:00Z",
        },
    )
    assert dual.status_code == 200
    body = dual.json()
    assert body["elderly_local"]["formatted_time"] == "08:00 AM"
    assert body["viewer_local"]["formatted_time"] == "09:30 PM"


def test_roles_endpoint_returns_seven_roles(test_client: TestClient):
    res = test_client.get("/api/v1/auth/roles")
    assert res.status_code == 200
    names = {r["name"] for r in res.json()}
    assert names == {
        "super_admin",
        "home_admin",
        "elderly",
        "family",
        "guardian",
        "caregiver",
        "doctor",
    }


def test_register_login_refresh_and_preferences(test_client: TestClient):
    # Prevent self-registering super_admin
    bad_role = test_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Unauthorized Admin",
            "email": "badadmin@example.com",
            "phone_country_code": "+91",
            "phone_number": "9123456789",
            "password": "Password123",
            "role_name": "super_admin",
        },
    )
    assert bad_role.status_code == 422

    # Valid registration with un-prefixed country code ('91') normalizes cleanly to '+91'
    reg_norm = test_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Raju Rao",
            "email": "raju@example.com",
            "phone_country_code": "91",
            "phone_number": "9123456700",
            "password": "Password123",
            "role_name": "family",
        },
    )
    assert reg_norm.status_code == 201
    assert reg_norm.json()["user"]["phone_country_code"] == "+91"

    # Valid registration for remote daughter in USA
    reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ananya Sharma",
            "email": "ananya@example.com",
            "phone_country_code": "+1",
            "phone_number": "2125550199",
            "password": "Password123",
            "role_name": "family",
            "preferred_language": "te",
            "country_code": "US",
            "timezone": "America/New_York",
            "date_format": "MM/DD/YYYY",
            "currency_code": "USD",
        },
    )
    assert reg.status_code == 201
    tokens = reg.json()
    assert tokens["user"]["role_name"] == "family"
    assert tokens["user"]["preferred_language"] == "te"

    # Duplicate email rejected
    dup = test_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Duplicate User",
            "email": "ananya@example.com",
            "phone_country_code": "+1",
            "phone_number": "2125550188",
            "password": "Password123",
            "role_name": "family",
        },
    )
    assert dup.status_code == 409

    # Login via email
    login_email = test_client.post(
        "/api/v1/auth/login",
        json={"identifier": "ananya@example.com", "password": "Password123"},
    )
    assert login_email.status_code == 200

    # Login via phone
    login_phone = test_client.post(
        "/api/v1/auth/login",
        json={"identifier": "2125550199", "password": "Password123"},
    )
    assert login_phone.status_code == 200
    access = login_phone.json()["access_token"]
    refresh = login_phone.json()["refresh_token"]

    # Refresh token
    ref = test_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200

    # /auth/me & preferences update
    me = test_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["email"] == "ananya@example.com"

    pref = test_client.patch(
        "/api/v1/auth/me/preferences",
        headers={"Authorization": f"Bearer {access}"},
        json={"preferred_language": "hi", "timezone": "Europe/London", "currency_code": "GBP"},
    )
    assert pref.status_code == 200
    assert pref.json()["preferred_language"] == "hi"
    assert pref.json()["timezone"] == "Europe/London"
    assert pref.json()["currency_code"] == "GBP"


def test_forgot_and_reset_password_flow(test_client: TestClient):
    test_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Savitri Devi",
            "email": "savitri@example.com",
            "phone_country_code": "+91",
            "phone_number": "9876543210",
            "password": "OldPassword1",
            "role_name": "elderly",
        },
    )

    forgot = test_client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "savitri@example.com"},
    )
    assert forgot.status_code == 200
    raw_token = forgot.json()["reset_token_preview"]
    assert raw_token

    reset = test_client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPassword9"},
    )
    assert reset.status_code == 200

    # Reuse of same token must fail
    reuse = test_client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPassword9"},
    )
    assert reuse.status_code == 400

    # Old password fails, new password succeeds
    old_login = test_client.post(
        "/api/v1/auth/login",
        json={"identifier": "savitri@example.com", "password": "OldPassword1"},
    )
    assert old_login.status_code == 401

    new_login = test_client.post(
        "/api/v1/auth/login",
        json={"identifier": "savitri@example.com", "password": "NewPassword9"},
    )
    assert new_login.status_code == 200


def test_rbac_enforcement(test_client: TestClient):
    # Family user cannot access admin endpoints
    fam_reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Family User",
            "email": "fam@example.com",
            "phone_country_code": "+91",
            "phone_number": "9888877777",
            "password": "Password123",
            "role_name": "family",
        },
    )
    fam_token = fam_reg.json()["access_token"]
    forbidden = test_client.get(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {fam_token}"},
    )
    assert forbidden.status_code == 403

    # Super admin can access users and audit logs
    admin_login = test_client.post(
        "/api/v1/auth/login",
        json={"identifier": "admin@test.ayuorbit", "password": "AdminPass123"},
    )
    admin_token = admin_login.json()["access_token"]
    users_res = test_client.get(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert users_res.status_code == 200
    assert len(users_res.json()) >= 2

    logs_res = test_client.get(
        "/api/v1/users/audit-logs",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert logs_res.status_code == 200
    assert len(logs_res.json()) >= 1
