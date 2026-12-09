"""Idempotent database seed script for all roles, demo profiles, medicines, vitals, and IoT device."""

from datetime import date, time, timedelta
from decimal import Decimal

from sqlalchemy import select

from backend.database import Base, SessionLocal, engine, utcnow
from backend.models.care_network import (
    CaregiverAssignment,
    ConsentRecord,
    Doctor,
    ElderlyProfile,
    Facility,
    FamilyAccessPermission,
    FamilyMember,
    Room,
)
from backend.models.clinical import Appointment
from backend.models.medication import (
    Medicine,
    MedicineInventory,
    MedicinePurchase,
    MedicineSchedule,
)
from backend.models.monitoring import (
    EmergencyContact,
    HealthReading,
    SensorDevice,
)
from backend.models.user import Role, User
from backend.services.auth_service import ensure_default_roles, hash_password
from backend.services.medication_service import generate_logs_for_date

DEMO_USERS = [
    {
        "role": "super_admin",
        "full_name": "Arjun Mehta (Demo Super Admin)",
        "email": "superadmin@ayuorbit.demo",
        "phone_country_code": "+91",
        "phone_number": "9000000001",
        "password": "DemoPass123",
        "preferred_language": "en",
        "country_code": "IN",
        "timezone": "Asia/Kolkata",
        "date_format": "DD/MM/YYYY",
        "currency_code": "INR",
    },
    {
        "role": "home_admin",
        "full_name": "Kavitha Rao (Demo Home Admin)",
        "email": "homeadmin@ayuorbit.demo",
        "phone_country_code": "+91",
        "phone_number": "9000000002",
        "password": "DemoPass123",
        "preferred_language": "te",
        "country_code": "IN",
        "timezone": "Asia/Kolkata",
        "date_format": "DD/MM/YYYY",
        "currency_code": "INR",
    },
    {
        "role": "elderly",
        "full_name": "Savitri Devi (Demo Elderly Mother)",
        "email": "savitri@ayuorbit.demo",
        "phone_country_code": "+91",
        "phone_number": "9000000003",
        "password": "DemoPass123",
        "preferred_language": "te",
        "country_code": "IN",
        "timezone": "Asia/Kolkata",
        "date_format": "DD/MM/YYYY",
        "currency_code": "INR",
    },
    {
        "role": "family",
        "full_name": "Ananya Sharma (Demo Daughter - USA)",
        "email": "ananya@ayuorbit.demo",
        "phone_country_code": "+1",
        "phone_number": "2125550104",
        "password": "DemoPass123",
        "preferred_language": "en",
        "country_code": "US",
        "timezone": "America/New_York",
        "date_format": "MM/DD/YYYY",
        "currency_code": "USD",
    },
    {
        "role": "guardian",
        "full_name": "Vikram Nair (Demo Guardian - UK)",
        "email": "guardian@ayuorbit.demo",
        "phone_country_code": "+44",
        "phone_number": "7700900005",
        "password": "DemoPass123",
        "preferred_language": "hi",
        "country_code": "GB",
        "timezone": "Europe/London",
        "date_format": "DD/MM/YYYY",
        "currency_code": "GBP",
    },
    {
        "role": "caregiver",
        "full_name": "Ramesh Kumar (Demo Caregiver)",
        "email": "caregiver@ayuorbit.demo",
        "phone_country_code": "+91",
        "phone_number": "9000000006",
        "password": "DemoPass123",
        "preferred_language": "hi",
        "country_code": "IN",
        "timezone": "Asia/Kolkata",
        "date_format": "DD/MM/YYYY",
        "currency_code": "INR",
    },
    {
        "role": "doctor",
        "full_name": "Dr. Priya Reddy (Demo Physician)",
        "email": "doctor@ayuorbit.demo",
        "phone_country_code": "+91",
        "phone_number": "9000000007",
        "password": "DemoPass123",
        "preferred_language": "en",
        "country_code": "IN",
        "timezone": "Asia/Kolkata",
        "date_format": "DD/MM/YYYY",
        "currency_code": "INR",
    },
]


def seed_database() -> None:
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_default_roles(db)
        roles = {r.name: r for r in db.scalars(select(Role)).all()}
        users_by_email: dict[str, User] = {}

        for item in DEMO_USERS:
            user = db.scalar(select(User).where(User.email == item["email"]))
            if not user:
                user = User(
                    role_id=roles[item["role"]].id,
                    full_name=item["full_name"],
                    email=item["email"],
                    phone_country_code=item["phone_country_code"],
                    phone_number=item["phone_number"],
                    password_hash=hash_password(item["password"]),
                    preferred_language=item["preferred_language"],
                    country_code=item["country_code"],
                    timezone=item["timezone"],
                    date_format=item["date_format"],
                    currency_code=item["currency_code"],
                    is_active=True,
                    is_verified=True,
                )
                db.add(user)
                db.flush()
            users_by_email[item["email"]] = user

        # Facility & room
        facility = db.scalar(select(Facility).where(Facility.name == "AyuCare Senior Living Hyderabad"))
        if not facility:
            facility = Facility(
                name="AyuCare Senior Living Hyderabad",
                registration_number="DEMO-FAC-001",
                address="Road No. 12, Banjara Hills",
                city="Hyderabad",
                state="Telangana",
                country_code="IN",
                timezone="Asia/Kolkata",
                phone="+91-40-55550100",
                email="care@ayuorbit.demo",
                admin_user_id=users_by_email["homeadmin@ayuorbit.demo"].id,
            )
            db.add(facility)
            db.flush()

        room = db.scalar(
            select(Room).where(Room.facility_id == facility.id, Room.room_number == "104")
        )
        if not room:
            room = Room(
                facility_id=facility.id,
                room_number="104",
                floor="1st",
                wing="East",
                capacity=1,
                is_occupied=True,
            )
            db.add(room)
            db.flush()

        # Doctor
        doctor = db.scalar(
            select(Doctor).where(Doctor.user_id == users_by_email["doctor@ayuorbit.demo"].id)
        )
        if not doctor:
            doctor = Doctor(
                user_id=users_by_email["doctor@ayuorbit.demo"].id,
                full_name="Dr. Priya Reddy",
                specialization="Geriatric & General Medicine",
                hospital_name="Apollo Jubilee Hills Demo Clinic",
                license_number="DEMO-MED-2026",
                phone="+919000000007",
                email="doctor@ayuorbit.demo",
                country_code="IN",
                timezone="Asia/Kolkata",
            )
            db.add(doctor)
            db.flush()

        # Elderly profile
        elderly_user = users_by_email["savitri@ayuorbit.demo"]
        profile = db.scalar(select(ElderlyProfile).where(ElderlyProfile.user_id == elderly_user.id))
        if profile:
            existing_met = db.scalar(
                select(Medicine).where(Medicine.elderly_id == profile.id, Medicine.name == "Metformin 500mg")
            )
            if existing_met and not existing_met.medicine_image_url:
                existing_met.medicine_image_url = "/assets/img/tablet-metformin.png"
        if not profile:
            profile = ElderlyProfile(
                user_id=elderly_user.id,
                facility_id=facility.id,
                room_id=room.id,
                primary_doctor_id=doctor.id,
                full_name="Savitri Devi",
                date_of_birth=date(1952, 5, 14),
                age=74,
                gender="Female",
                blood_group="O+",
                address="Room 104, AyuCare Senior Living, Hyderabad",
                city="Hyderabad",
                country_code="IN",
                timezone="Asia/Kolkata",
                preferred_language="te",
                contact_phone="+919000000003",
                allergies="Penicillin (mild rash)",
                medical_conditions="Type 2 Diabetes, Mild Hypertension",
                medical_history="Routine geriatric checkups; stable mobility.",
                living_situation="old_age_home",
            )
            db.add(profile)
            db.flush()

            # Family & guardian permissions
            for fam_email, rel, is_guard in [
                ("ananya@ayuorbit.demo", "daughter", False),
                ("guardian@ayuorbit.demo", "nephew_guardian", True),
            ]:
                fu = users_by_email[fam_email]
                fm = FamilyMember(
                    user_id=fu.id,
                    elderly_id=profile.id,
                    relationship_type=rel,
                    is_primary_contact=(rel == "daughter"),
                    is_guardian=is_guard,
                )
                db.add(fm)
                db.flush()
                db.add(
                    FamilyAccessPermission(
                        family_member_id=fm.id,
                        elderly_id=profile.id,
                        can_view_medications=True,
                        can_manage_medications=True,
                        can_view_medical_records=True,
                        can_upload_medical_records=True,
                        can_view_vitals=True,
                        can_receive_sos=True,
                        can_manage_appointments=True,
                        granted_by_user_id=elderly_user.id,
                    )
                )
                db.add(
                    ConsentRecord(
                        elderly_id=profile.id,
                        granted_to_user_id=fu.id,
                        consent_type="family_care_monitoring",
                        granted_by_user_id=elderly_user.id,
                        is_granted=True,
                    )
                )

            # Caregiver assignment
            db.add(
                CaregiverAssignment(
                    caregiver_user_id=users_by_email["caregiver@ayuorbit.demo"].id,
                    elderly_id=profile.id,
                    facility_id=facility.id,
                    shift_name="Morning Shift",
                    shift_start_time=time(7, 0),
                    shift_end_time=time(15, 0),
                    is_primary=True,
                    is_active=True,
                )
            )

            # Emergency contact
            db.add(
                EmergencyContact(
                    elderly_id=profile.id,
                    full_name="Ananya Sharma",
                    relationship_label="Daughter (USA)",
                    phone_country_code="+1",
                    phone_number="2125550104",
                    email="ananya@ayuorbit.demo",
                    priority_order=1,
                    notify_sms=True,
                    notify_call=True,
                )
            )

            # Sample Medicines & Inventory
            today = utcnow().date()
            med1 = Medicine(
                elderly_id=profile.id,
                doctor_id=doctor.id,
                created_by_user_id=doctor.user_id,
                name="Metformin 500mg",
                dosage="1 tablet",
                form_type="tablet",
                quantity_per_strip=15,
                daily_frequency=1,
                food_instruction="after_food",
                start_date=today - timedelta(days=5),
                medicine_image_url="/assets/img/tablet-metformin.png",
                notes="Morning dose after breakfast.",
            )
            db.add(med1)
            db.flush()
            db.add(
                MedicineSchedule(
                    medicine_id=med1.id,
                    elderly_id=profile.id,
                    scheduled_time_local=time(8, 0),
                    timezone="Asia/Kolkata",
                    dosage_units=Decimal("1.00"),
                )
            )
            inv1 = MedicineInventory(
                medicine_id=med1.id,
                elderly_id=profile.id,
                total_purchased=15,
                remaining_quantity=Decimal("12.00"),
                refill_threshold=5,
                latest_purchase_date=today - timedelta(days=3),
                expiry_date=today + timedelta(days=180),
                estimated_finish_date=today + timedelta(days=12),
            )
            db.add(inv1)
            db.flush()
            db.add(
                MedicinePurchase(
                    inventory_id=inv1.id,
                    medicine_id=med1.id,
                    elderly_id=profile.id,
                    quantity_added=15,
                    strips_count=1,
                    purchase_date=today - timedelta(days=3),
                    expiry_date=today + timedelta(days=180),
                    cost_amount=Decimal("45.00"),
                    currency_code="INR",
                    pharmacy_name="Apollo Pharmacy Demo",
                )
            )

            med2 = Medicine(
                elderly_id=profile.id,
                doctor_id=doctor.id,
                created_by_user_id=doctor.user_id,
                name="Amlodipine 5mg",
                dosage="1 tablet",
                form_type="tablet",
                quantity_per_strip=15,
                daily_frequency=1,
                food_instruction="after_food",
                start_date=today - timedelta(days=2),
                medicine_image_url="/assets/img/tablet-amlodipine.png",
                notes="Evening blood pressure tablet after dinner.",
            )
            db.add(med2)
            db.flush()
            db.add(
                MedicineSchedule(
                    medicine_id=med2.id,
                    elderly_id=profile.id,
                    scheduled_time_local=time(20, 0),
                    timezone="Asia/Kolkata",
                    dosage_units=Decimal("1.00"),
                )
            )
            inv2 = MedicineInventory(
                medicine_id=med2.id,
                elderly_id=profile.id,
                total_purchased=15,
                remaining_quantity=Decimal("14.00"),
                refill_threshold=5,
                latest_purchase_date=today - timedelta(days=1),
                expiry_date=today + timedelta(days=240),
                estimated_finish_date=today + timedelta(days=14),
            )
            db.add(inv2)

            # Upcoming Appointment
            db.add(
                Appointment(
                    elderly_id=profile.id,
                    doctor_id=doctor.id,
                    created_by_user_id=users_by_email["ananya@ayuorbit.demo"].id,
                    doctor_name="Dr. Priya Reddy",
                    hospital_name="Apollo Jubilee Hills Demo Clinic",
                    appointment_at_utc=utcnow() + timedelta(days=3),
                    timezone="Asia/Kolkata",
                    reason="Quarterly diabetes & blood pressure review",
                    follow_up_date=today + timedelta(days=90),
                )
            )

            # ESP32 Smart Home Device & Sample Health Readings
            device = SensorDevice(
                device_uid="ESP32-ROOM104-DEMO",
                elderly_id=profile.id,
                facility_id=facility.id,
                room_id=room.id,
                device_name="Room 104 Health & Nightlight Node",
                device_type="esp32_smart_home",
                mqtt_topic="ayuorbit/devices/ESP32-ROOM104-DEMO/telemetry",
                firmware_version="1.0.0",
                status="online",
                last_seen_at_utc=utcnow(),
            )
            db.add(device)
            db.flush()

            for offset_h, hr, spo2, temp in [
                (24, 74, 97.5, 36.6),
                (18, 76, 97.0, 36.7),
                (12, 72, 98.0, 36.6),
                (6, 75, 97.2, 36.8),
                (1, 78, 97.4, 36.7),
            ]:
                db.add(
                    HealthReading(
                        elderly_id=profile.id,
                        device_id=device.id,
                        heart_rate_bpm=Decimal(str(hr)),
                        estimated_spo2_pct=Decimal(str(spo2)),
                        temperature_c=Decimal(str(temp)),
                        activity_level="resting",
                        step_count=1420,
                        is_estimated=True,
                        is_anomalous=False,
                        source="esp32_mqtt",
                        recorded_at_utc=utcnow() - timedelta(hours=offset_h),
                    )
                )

            generate_logs_for_date(db, profile, today)

        db.commit()
        print("AyuOrbit full demonstration seed complete.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
