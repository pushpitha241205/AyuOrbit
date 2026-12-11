from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.config import get_settings
from backend.database import Base, get_db
from backend.main import app
from backend.models.user import Role, User
from backend.services.auth_service import ensure_default_roles, hash_password


@pytest.fixture()
def full_client(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_full.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    get_settings.cache_clear()

    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    try:
        ensure_default_roles(db)
        roles = {r.name: r for r in db.scalars(select(Role)).all()}
        seed_accounts = [
            ("super_admin", "Super Admin", "super@test.org", "+91", "9000000010", "Asia/Kolkata", "en"),
            ("home_admin", "Home Admin", "home@test.org", "+91", "9000000011", "Asia/Kolkata", "en"),
            ("elderly", "Savitri Devi", "elder@test.org", "+91", "9000000012", "Asia/Kolkata", "te"),
            ("family", "Ananya USA", "daughter@test.org", "+1", "2125550113", "America/New_York", "en"),
            ("family", "Unlinked Stranger", "stranger@test.org", "+1", "2125550114", "America/New_York", "en"),
            ("caregiver", "Ramesh CG", "cg@test.org", "+91", "9000000015", "Asia/Kolkata", "hi"),
            ("doctor", "Dr. Priya", "doc@test.org", "+91", "9000000016", "Asia/Kolkata", "en"),
        ]
        for role_name, full_name, email, cc, phone, tz, lang in seed_accounts:
            db.add(
                User(
                    role_id=roles[role_name].id,
                    full_name=full_name,
                    email=email,
                    phone_country_code=cc,
                    phone_number=phone,
                    password_hash=hash_password("TestPass123"),
                    preferred_language=lang,
                    country_code="US" if cc == "+1" else "IN",
                    timezone=tz,
                    date_format="DD/MM/YYYY",
                    currency_code="USD" if cc == "+1" else "INR",
                    is_active=True,
                    is_verified=True,
                )
            )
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
    get_settings.cache_clear()


def _login(client: TestClient, email: str, password: str = "TestPass123") -> tuple[dict, dict]:
    res = client.post("/api/v1/auth/login", json={"identifier": email, "password": password})
    assert res.status_code == 200
    data = res.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


def test_end_to_end_phases_2_to_9(full_client: TestClient):
    h_super, _ = _login(full_client, "super@test.org")
    h_home, _ = _login(full_client, "home@test.org")
    h_elder, u_elder = _login(full_client, "elder@test.org")
    h_daughter, u_daughter = _login(full_client, "daughter@test.org")
    h_stranger, _ = _login(full_client, "stranger@test.org")
    h_cg, u_cg = _login(full_client, "cg@test.org")
    h_doc, u_doc = _login(full_client, "doc@test.org")

    # Phase 2: Facility, Room, Doctor, Elderly Profile, Permissions, Caregiver Assignment
    fac = full_client.post(
        "/api/v1/facilities",
        headers=h_home,
        json={"name": "AyuHome Demo", "address": "Banjara Hills", "city": "Hyderabad", "phone": "+9140123456"},
    )
    assert fac.status_code == 201
    fac_id = fac.json()["id"]

    room = full_client.post(
        "/api/v1/rooms",
        headers=h_home,
        json={"facility_id": fac_id, "room_number": "201", "capacity": 1},
    )
    assert room.status_code == 201

    doc = full_client.post(
        "/api/v1/doctors",
        headers=h_doc,
        json={"full_name": "Dr. Priya", "specialization": "Geriatrics", "hospital_name": "Apollo"},
    )
    assert doc.status_code == 201
    doc_id = doc.json()["id"]

    ep = full_client.post(
        "/api/v1/elderly-profiles",
        headers=h_daughter,
        json={
            "user_id": u_elder["id"],
            "facility_id": fac_id,
            "room_id": room.json()["id"],
            "primary_doctor_id": doc_id,
            "full_name": "Savitri Devi",
            "age": 74,
            "blood_group": "O+",
            "timezone": "Asia/Kolkata",
            "preferred_language": "te",
            "living_situation": "old_age_home",
            "relationship_to_creator": "mother",
        },
    )
    assert ep.status_code == 201
    elderly_id = ep.json()["id"]

    # Unlinked stranger gets 403
    assert full_client.get(f"/api/v1/elderly-profiles/{elderly_id}", headers=h_stranger).status_code == 403

    # Assign caregiver
    assign = full_client.post(
        "/api/v1/caregiver-assignments",
        headers=h_daughter,
        json={"caregiver_user_id": u_cg["id"], "elderly_id": elderly_id, "shift_name": "Morning"},
    )
    assert assign.status_code == 201

    # Add emergency contact
    ec = full_client.post(
        "/api/v1/emergency-contacts",
        headers=h_daughter,
        json={
            "elderly_id": elderly_id,
            "full_name": "Ananya USA",
            "relationship_label": "Daughter",
            "phone_country_code": "+1",
            "phone_number": "2125550113",
            "priority_order": 1,
        },
    )
    assert ec.status_code == 201

    # Phase 3 & 4: Medicines, Confirmation vs Dismissal, Inventory & Escalations
    today_str = datetime.now(timezone.utc).date().isoformat()
    med = full_client.post(
        "/api/v1/medicines",
        headers=h_daughter,
        json={
            "elderly_id": elderly_id,
            "name": "Metformin 500mg",
            "dosage": "1 tablet",
            "quantity_per_strip": 15,
            "daily_frequency": 1,
            "food_instruction": "after_food",
            "start_date": today_str,
            "schedules": [
                {
                    "scheduled_time_local": "08:00:00",
                    "first_reminder_offset_min": 0,
                    "second_reminder_offset_min": 15,
                    "caregiver_escalate_min": 30,
                    "family_escalate_min": 45,
                }
            ],
            "initial_quantity": 15,
            "refill_threshold": 14,
            "expiry_date": (datetime.now(timezone.utc).date() + timedelta(days=90)).isoformat(),
        },
    )
    assert med.status_code == 201
    med_id = med.json()["id"]

    logs = full_client.get(f"/api/v1/elderly-profiles/{elderly_id}/medication-logs", headers=h_elder).json()
    assert len(logs) == 1
    log_id = logs[0]["id"]

    # Dismissing alarm must NOT confirm consumption or deduct inventory
    dismiss = full_client.post(f"/api/v1/medication-logs/{log_id}/dismiss-alarm", headers=h_elder)
    assert dismiss.status_code == 200
    assert dismiss.json()["status"] == "unconfirmed"
    inv_after_dismiss = full_client.get(f"/api/v1/elderly-profiles/{elderly_id}/inventory", headers=h_daughter).json()
    assert float(inv_after_dismiss[0]["remaining_quantity"]) == 15.0

    # Confirming medicine sets self_confirmed, deducts 1 tablet -> 14, triggers low-stock alert (threshold 14)
    confirm = full_client.post(
        f"/api/v1/medication-logs/{log_id}/confirm",
        headers=h_elder,
        json={"confirmation_method": "in_app_button"},
    )
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "self_confirmed"
    inv_after_confirm = full_client.get(f"/api/v1/elderly-profiles/{elderly_id}/inventory", headers=h_daughter).json()
    assert float(inv_after_confirm[0]["remaining_quantity"]) == 14.0
    assert inv_after_confirm[0]["is_low_stock"] is True

    # Purchase refill adds stock back
    purch = full_client.post(
        f"/api/v1/medicines/{med_id}/purchases",
        headers=h_daughter,
        json={"quantity_added": 15, "strips_count": 1, "purchase_date": today_str, "pharmacy_name": "Apollo"},
    )
    assert purch.status_code == 200
    assert float(purch.json()["remaining_quantity"]) == 29.0

    # Escalation test on a second unconfirmed medicine
    med2 = full_client.post(
        "/api/v1/medicines",
        headers=h_doc,
        json={
            "elderly_id": elderly_id,
            "name": "Amlodipine 5mg",
            "dosage": "1 tablet",
            "start_date": today_str,
            "schedules": [{"scheduled_time_local": "07:00:00"}],
            "initial_quantity": 10,
        },
    )
    assert med2.status_code == 201
    future_sim = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    esc = full_client.post(
        "/api/v1/medications/evaluate-escalations",
        headers=h_super,
        params={"elderly_id": elderly_id, "simulated_now_utc": future_sim},
    )
    assert esc.status_code == 200
    assert esc.json()["marked_missed"] >= 1

    # Phase 5: Medical Records & Appointments
    rec = full_client.post(
        "/api/v1/medical-records",
        headers=h_daughter,
        data={"elderly_id": str(elderly_id), "report_type": "blood_report", "title": "HbA1c Lab Report"},
        files={"file": ("hba1c.txt", b"HbA1c: 6.4% (Demo Record)", "text/plain")},
    )
    assert rec.status_code == 201
    dl_url = rec.json()["download_url"]
    assert full_client.get(dl_url, headers=h_doc).status_code == 200
    assert full_client.get(dl_url, headers=h_stranger).status_code == 403

    appt = full_client.post(
        "/api/v1/appointments",
        headers=h_daughter,
        json={
            "elderly_id": elderly_id,
            "doctor_id": doc_id,
            "doctor_name": "Dr. Priya",
            "hospital_name": "Apollo Clinic",
            "appointment_datetime_local": (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%dT10:00:00"),
            "reason": "Routine Checkup",
        },
    )
    assert appt.status_code == 201
    assert appt.json()["elderly_local_time"]["timezone"] == "Asia/Kolkata"
    assert appt.json()["viewer_local_time"]["timezone"] == "America/New_York"

    # Phase 7: SOS Alert + Caregiver Acknowledge & Resolve
    sos = full_client.post(
        "/api/v1/sos",
        headers=h_elder,
        json={"elderly_id": elderly_id, "message": "Dizzy near kitchen"},
    )
    assert sos.status_code == 201
    alert_id = sos.json()["id"]

    ack = full_client.post(f"/api/v1/emergency-alerts/{alert_id}/acknowledge", headers=h_cg)
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"

    res = full_client.post(
        f"/api/v1/emergency-alerts/{alert_id}/resolve",
        headers=h_cg,
        json={"resolution_notes": "Assisted resident to rest; vitals checked."},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "resolved"

    # Phase 8 & 9: IoT Device, Telemetry Ingestion, Scikit-Learn Health Trends & Voice Assistant
    dev = full_client.post(
        "/api/v1/iot/devices",
        headers=h_home,
        json={"device_uid": "ESP32-TEST-201", "elderly_id": elderly_id, "device_name": "Room 201 Node"},
    )
    assert dev.status_code == 201

    for hr in [72, 74, 73, 75, 132]:
        ingest = full_client.post(
            "/api/v1/iot/ingest",
            headers=h_home,
            json={"device_uid": "ESP32-TEST-201", "event_type": "vitals", "heart_rate_bpm": hr, "estimated_spo2_pct": 97},
        )
        assert ingest.status_code == 200

    trends = full_client.get(f"/api/v1/ai/elderly-profiles/{elderly_id}/health-trends", headers=h_daughter)
    assert trends.status_code == 200
    t_body = trends.json()
    assert t_body["reading_count"] == 5
    assert "IsolationForest (active)" in t_body["ml_model"]
    assert len(t_body["rule_alerts"]) >= 1
    assert "not a medical diagnosis" in t_body["disclaimer"].lower()

    # Voice assistant EN / TE / HI + Prescription refusal
    vq_en = full_client.post(
        "/api/v1/ai/voice-query",
        headers=h_elder,
        json={"elderly_id": elderly_id, "query_text": "When is my next appointment?", "language": "en"},
    )
    assert vq_en.status_code == 200
    assert vq_en.json()["intent"] == "next_appointment"

    vq_te = full_client.post(
        "/api/v1/ai/voice-query",
        headers=h_elder,
        json={"elderly_id": elderly_id, "query_text": "నా తదుపరి డాక్టర్ అపాయింట్‌మెంట్ ఎప్పుడు?", "language": "te"},
    )
    assert vq_te.status_code == 200
    assert vq_te.json()["language"] == "te"

    vq_hi = full_client.post(
        "/api/v1/ai/voice-query",
        headers=h_elder,
        json={"elderly_id": elderly_id, "query_text": "मेरी बेटी को कॉल करें", "language": "hi"},
    )
    assert vq_hi.status_code == 200
    assert vq_hi.json()["intent"] == "call_family"
    assert vq_hi.json()["action_hint"].startswith("tel:+1")

    vq_block = full_client.post(
        "/api/v1/ai/voice-query",
        headers=h_elder,
        json={"elderly_id": elderly_id, "query_text": "Please prescribe a new antibiotic pill", "language": "en"},
    )
    assert vq_block.status_code == 200
    assert vq_block.json()["intent"] == "restricted_medical_advice"

    # IoT physical SOS button & experimental fall alert
    iot_sos = full_client.post(
        "/api/v1/iot/ingest",
        headers=h_home,
        json={"device_uid": "ESP32-TEST-201", "event_type": "physical_sos_button"},
    )
    assert iot_sos.status_code == 200
    assert "emergency_alert_id" in iot_sos.json()

    iot_fall = full_client.post(
        "/api/v1/iot/ingest",
        headers=h_home,
        json={"device_uid": "ESP32-TEST-201", "event_type": "experimental_fall_alert"},
    )
    assert iot_fall.status_code == 200
    assert "emergency_alert_id" in iot_fall.json()

    # Family permission revocation blocks access
    perms = full_client.get(f"/api/v1/elderly-profiles/{elderly_id}/family-permissions", headers=h_daughter).json()
    fm_id = perms[0]["family_member_id"]
    rev = full_client.delete(
        f"/api/v1/elderly-profiles/{elderly_id}/family-permissions/{fm_id}",
        headers=h_elder,
    )
    assert rev.status_code == 200
    assert full_client.get(f"/api/v1/elderly-profiles/{elderly_id}", headers=h_daughter).status_code == 403

    # All role dashboard frontend pages & new visual/PWA assets served cleanly
    for dash_path in [
        "/elderly/index.html",
        "/family/index.html",
        "/caregiver/index.html",
        "/doctor/index.html",
        "/admin/index.html",
        "/manifest.webmanifest",
        "/assets/img/wallpaper-snow.svg",
        "/assets/img/wallpaper-serenity.svg",
        "/assets/img/wallpaper-sunrise.svg",
        "/assets/img/wallpaper-ocean-orbit.svg",
        "/assets/img/tablet-metformin.png",
        "/assets/img/tablet-amlodipine.png",
        "/assets/img/icon-192.png",
        "/assets/img/icon-512.png",
        "/assets/js/wallpaper.js",
        "/assets/js/pwa-install.js",
    ]:
        assert full_client.get(dash_path).status_code == 200

    # Tablet photo upload & retrieval + login email notification check
    img_up = full_client.post(
        "/api/v1/medicines/upload-image",
        headers=h_doc,
        files={"file": ("pill.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert img_up.status_code == 200
    img_url = img_up.json()["image_url"]
    assert full_client.get(img_url).status_code == 200

    login_check = full_client.post(
        "/api/v1/auth/login",
        json={"identifier": "elder@test.org", "password": "TestPass123"},
    )
    assert login_check.status_code == 200
    assert login_check.json()["login_email_status"] is not None

    test_email_res = full_client.post("/api/v1/auth/test-email", headers=h_elder)
    assert test_email_res.status_code == 200
    assert test_email_res.json()["email"] == "elder@test.org"

    # Real-world scenario: Pushpa (elderly) + Varu (guardian) + 6-digit email OTP + fever alarm escalation
    assert full_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Pushpa",
            "email": "pushpa@example.com",
            "phone_country_code": "91",
            "phone_number": "9848011111",
            "password": "Password123",
            "role_name": "elderly",
        },
    ).status_code == 201
    assert full_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Varu",
            "email": "varu@example.com",
            "phone_country_code": "91",
            "phone_number": "9848022222",
            "password": "Password123",
            "role_name": "guardian",
        },
    ).status_code == 201

    otp_req = full_client.post(
        "/api/v1/auth/send-login-code",
        json={"identifier": "pushpa@example.com", "password": "Password123"},
    )
    assert otp_req.status_code == 200
    otp_code = otp_req.json()["dev_code_preview"]
    assert otp_code and len(otp_code) == 6

    otp_verify = full_client.post(
        "/api/v1/auth/verify-login-code",
        json={"identifier": "pushpa@example.com", "code": otp_code},
    )
    assert otp_verify.status_code == 200
    h_pushpa = {"Authorization": f"Bearer {otp_verify.json()['access_token']}"}
    h_varu, _ = _login(full_client, "varu@example.com", "Password123")

    # Varu creates Pushpa's profile linked via elderly_user_email
    p_prof = full_client.post(
        "/api/v1/elderly-profiles",
        headers=h_varu,
        json={
            "full_name": "Pushpa",
            "elderly_user_email": "pushpa@example.com",
            "age": 66,
            "medical_conditions": "Fever",
            "relationship_to_creator": "guardian",
        },
    )
    assert p_prof.status_code == 201
    pushpa_id = p_prof.json()["id"]

    # Pushpa can immediately see her profile and set a fever tablet alarm with 2-min guardian escalation
    assert len(full_client.get("/api/v1/elderly-profiles", headers=h_pushpa).json()) == 1
    fever_med = full_client.post(
        "/api/v1/medicines",
        headers=h_pushpa,
        json={
            "elderly_id": pushpa_id,
            "name": "Paracetamol 500mg (Fever)",
            "dosage": "1 tablet",
            "start_date": today_str,
            "schedules": [
                {
                    "scheduled_time_local": "05:52:00",
                    "first_reminder_offset_min": 0,
                    "second_reminder_offset_min": 1,
                    "caregiver_escalate_min": 1,
                    "family_escalate_min": 2,
                }
            ],
            "initial_quantity": 10,
        },
    )
    assert fever_med.status_code == 201

    # Simulate 2+ minutes passing without Pushpa confirming -> Guardian Varu receives email notification
    p_logs = full_client.get(f"/api/v1/elderly-profiles/{pushpa_id}/medication-logs", headers=h_pushpa).json()
    sched_dt = datetime.fromisoformat(p_logs[0]["scheduled_for_utc"].replace("Z", "+00:00"))
    esc_res = full_client.post(
        "/api/v1/medications/evaluate-escalations",
        headers=h_varu,
        params={"elderly_id": pushpa_id, "simulated_now_utc": (sched_dt + timedelta(minutes=3)).isoformat()},
    )
    assert esc_res.status_code == 200
    assert esc_res.json()["marked_missed"] == 1
    varu_notifs = full_client.get("/api/v1/notifications", headers=h_varu).json()
    assert any(n["category"] == "medication_missed" and n["channel"] == "email" for n in varu_notifs)

    # Automatic 24h doctor appointment reminder check
    from backend.services.clinical_service import process_appointment_reminders

    soon_appt = full_client.post(
        "/api/v1/appointments",
        headers=h_varu,
        json={
            "elderly_id": pushpa_id,
            "doctor_name": "Dr. Priya",
            "hospital_name": "Apollo",
            "appointment_datetime_local": (datetime.now(timezone.utc) + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%S"),
            "timezone": "UTC",
            "reason": "Fever follow-up",
        },
    )
    assert soon_appt.status_code == 201
    test_db_gen = app.dependency_overrides[get_db]()
    test_db = next(test_db_gen)
    try:
        sent_cnt = process_appointment_reminders(test_db)
        assert sent_cnt >= 1
    finally:
        test_db_gen.close()
    varu_notifs_after = full_client.get("/api/v1/notifications", headers=h_varu).json()
    assert any(n["category"] == "appointment_reminder" for n in varu_notifs_after)
