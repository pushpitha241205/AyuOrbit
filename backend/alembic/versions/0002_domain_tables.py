"""Phases 2-9: full domain tables

Revision ID: 0002_domain_tables
Revises: 0001_phase1
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_domain_tables"
down_revision = "0001_phase1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "facilities",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("registration_number", sa.String(100), nullable=True),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("city", sa.String(100), nullable=False),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("country_code", sa.String(5), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("phone", sa.String(40), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("admin_user_id", sa.BigInteger(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["admin_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_facilities_country", "facilities", ["country_code"])

    op.create_table(
        "rooms",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("facility_id", sa.BigInteger(), nullable=False),
        sa.Column("room_number", sa.String(50), nullable=False),
        sa.Column("floor", sa.String(30), nullable=True),
        sa.Column("wing", sa.String(50), nullable=True),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("is_occupied", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("facility_id", "room_number", name="uq_facility_room"),
    )

    op.create_table(
        "doctors",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("specialization", sa.String(150), nullable=True),
        sa.Column("hospital_name", sa.String(200), nullable=True),
        sa.Column("license_number", sa.String(100), nullable=True),
        sa.Column("phone", sa.String(40), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("country_code", sa.String(5), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "elderly_profiles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("facility_id", sa.BigInteger(), nullable=True),
        sa.Column("room_id", sa.BigInteger(), nullable=True),
        sa.Column("primary_doctor_id", sa.BigInteger(), nullable=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("gender", sa.String(30), nullable=True),
        sa.Column("profile_photo_url", sa.String(500), nullable=True),
        sa.Column("blood_group", sa.String(10), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("country_code", sa.String(5), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("preferred_language", sa.String(10), nullable=False),
        sa.Column("contact_phone", sa.String(40), nullable=True),
        sa.Column("allergies", sa.Text(), nullable=True),
        sa.Column("medical_conditions", sa.Text(), nullable=True),
        sa.Column("medical_history", sa.Text(), nullable=True),
        sa.Column("living_situation", sa.String(50), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["primary_doctor_id"], ["doctors.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ep_user", "elderly_profiles", ["user_id"])
    op.create_index("idx_ep_facility", "elderly_profiles", ["facility_id"])

    op.create_table(
        "family_members",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("relationship_type", sa.String(50), nullable=False),
        sa.Column("is_primary_contact", sa.Boolean(), nullable=False),
        sa.Column("is_guardian", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "elderly_id", name="uq_family_elderly"),
    )

    op.create_table(
        "family_access_permissions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("family_member_id", sa.BigInteger(), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("can_view_medications", sa.Boolean(), nullable=False),
        sa.Column("can_manage_medications", sa.Boolean(), nullable=False),
        sa.Column("can_view_medical_records", sa.Boolean(), nullable=False),
        sa.Column("can_upload_medical_records", sa.Boolean(), nullable=False),
        sa.Column("can_view_vitals", sa.Boolean(), nullable=False),
        sa.Column("can_receive_sos", sa.Boolean(), nullable=False),
        sa.Column("can_manage_appointments", sa.Boolean(), nullable=False),
        sa.Column("granted_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["family_member_id"], ["family_members.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("family_member_id", "elderly_id", name="uq_fap_fm_elderly"),
    )

    op.create_table(
        "caregiver_assignments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("caregiver_user_id", sa.BigInteger(), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("facility_id", sa.BigInteger(), nullable=True),
        sa.Column("shift_name", sa.String(50), nullable=True),
        sa.Column("shift_start_time", sa.Time(), nullable=True),
        sa.Column("shift_end_time", sa.Time(), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["caregiver_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ca_caregiver", "caregiver_assignments", ["caregiver_user_id", "is_active"])
    op.create_index("idx_ca_elderly", "caregiver_assignments", ["elderly_id", "is_active"])

    op.create_table(
        "consent_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("granted_to_user_id", sa.BigInteger(), nullable=False),
        sa.Column("consent_type", sa.String(60), nullable=False),
        sa.Column("granted_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("is_granted", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("granted_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["granted_to_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_cr_elderly", "consent_records", ["elderly_id", "is_granted"])

    op.create_table(
        "medicines",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("doctor_id", sa.BigInteger(), nullable=True),
        sa.Column("created_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("dosage", sa.String(100), nullable=False),
        sa.Column("form_type", sa.String(50), nullable=False),
        sa.Column("quantity_per_strip", sa.Integer(), nullable=False),
        sa.Column("daily_frequency", sa.Integer(), nullable=False),
        sa.Column("food_instruction", sa.String(30), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("medicine_image_url", sa.String(500), nullable=True),
        sa.Column("prescription_attachment_url", sa.String(500), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_med_elderly", "medicines", ["elderly_id", "is_active"])

    op.create_table(
        "medicine_schedules",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("medicine_id", sa.BigInteger(), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("scheduled_time_local", sa.Time(), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("dosage_units", sa.Numeric(6, 2), nullable=False),
        sa.Column("first_reminder_offset_min", sa.Integer(), nullable=False),
        sa.Column("second_reminder_offset_min", sa.Integer(), nullable=False),
        sa.Column("caregiver_escalate_min", sa.Integer(), nullable=False),
        sa.Column("family_escalate_min", sa.Integer(), nullable=False),
        sa.Column("voice_call_escalate_min", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ms_elderly", "medicine_schedules", ["elderly_id", "is_active"])

    op.create_table(
        "medication_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("schedule_id", sa.BigInteger(), nullable=False),
        sa.Column("medicine_id", sa.BigInteger(), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("scheduled_for_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("confirmed_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("confirmation_method", sa.String(40), nullable=True),
        sa.Column("alarm_dismissed_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("escalation_level", sa.Integer(), nullable=False),
        sa.Column("caregiver_acknowledged_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("caregiver_user_id", sa.BigInteger(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["caregiver_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["confirmed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["schedule_id"], ["medicine_schedules.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ml_elderly_date", "medication_logs", ["elderly_id", "scheduled_for_utc"])
    op.create_index("idx_ml_status", "medication_logs", ["status"])

    op.create_table(
        "medicine_inventory",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("medicine_id", sa.BigInteger(), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("total_purchased", sa.Integer(), nullable=False),
        sa.Column("remaining_quantity", sa.Numeric(8, 2), nullable=False),
        sa.Column("refill_threshold", sa.Integer(), nullable=False),
        sa.Column("latest_purchase_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("estimated_finish_date", sa.Date(), nullable=True),
        sa.Column("low_stock_alert_sent", sa.Boolean(), nullable=False),
        sa.Column("expiry_alert_sent", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("medicine_id"),
    )
    op.create_index("idx_mi_elderly", "medicine_inventory", ["elderly_id"])
    op.create_index("idx_mi_expiry", "medicine_inventory", ["expiry_date"])

    op.create_table(
        "medicine_purchases",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("inventory_id", sa.BigInteger(), nullable=False),
        sa.Column("medicine_id", sa.BigInteger(), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("quantity_added", sa.Integer(), nullable=False),
        sa.Column("strips_count", sa.Integer(), nullable=True),
        sa.Column("purchase_date", sa.Date(), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("cost_amount", sa.Numeric(10, 2), nullable=True),
        sa.Column("currency_code", sa.String(10), nullable=False),
        sa.Column("pharmacy_name", sa.String(200), nullable=True),
        sa.Column("recorded_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["inventory_id"], ["medicine_inventory.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "hospital_visits",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("doctor_id", sa.BigInteger(), nullable=True),
        sa.Column("hospital_name", sa.String(200), nullable=False),
        sa.Column("doctor_name", sa.String(150), nullable=True),
        sa.Column("visit_date", sa.Date(), nullable=False),
        sa.Column("visit_type", sa.String(50), nullable=False),
        sa.Column("diagnosis_summary", sa.Text(), nullable=True),
        sa.Column("discharge_notes", sa.Text(), nullable=True),
        sa.Column("follow_up_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_hv_elderly", "hospital_visits", ["elderly_id", "visit_date"])

    op.create_table(
        "medical_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("hospital_visit_id", sa.BigInteger(), nullable=True),
        sa.Column("doctor_id", sa.BigInteger(), nullable=True),
        sa.Column("uploaded_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("report_type", sa.String(60), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("hospital_name", sa.String(200), nullable=True),
        sa.Column("doctor_name", sa.String(150), nullable=True),
        sa.Column("visit_date", sa.Date(), nullable=True),
        sa.Column("follow_up_date", sa.Date(), nullable=True),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("file_mime_type", sa.String(100), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hospital_visit_id"], ["hospital_visits.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_mr_elderly", "medical_records", ["elderly_id", "visit_date"])

    op.create_table(
        "appointments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("doctor_id", sa.BigInteger(), nullable=True),
        sa.Column("created_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("doctor_name", sa.String(150), nullable=False),
        sa.Column("hospital_name", sa.String(200), nullable=False),
        sa.Column("appointment_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("follow_up_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("reminder_sent", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_appt_elderly_time", "appointments", ["elderly_id", "appointment_at_utc"])

    op.create_table(
        "sensor_devices",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("device_uid", sa.String(100), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=True),
        sa.Column("facility_id", sa.BigInteger(), nullable=True),
        sa.Column("room_id", sa.BigInteger(), nullable=True),
        sa.Column("device_name", sa.String(150), nullable=False),
        sa.Column("device_type", sa.String(60), nullable=False),
        sa.Column("mqtt_topic", sa.String(200), nullable=True),
        sa.Column("firmware_version", sa.String(40), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("last_seen_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("device_uid"),
    )

    op.create_table(
        "health_readings",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("device_id", sa.BigInteger(), nullable=True),
        sa.Column("heart_rate_bpm", sa.Numeric(5, 2), nullable=True),
        sa.Column("estimated_spo2_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("temperature_c", sa.Numeric(5, 2), nullable=True),
        sa.Column("activity_level", sa.String(40), nullable=True),
        sa.Column("step_count", sa.Integer(), nullable=True),
        sa.Column("is_estimated", sa.Boolean(), nullable=False),
        sa.Column("is_anomalous", sa.Boolean(), nullable=False),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("recorded_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["device_id"], ["sensor_devices.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_hr_elderly_time", "health_readings", ["elderly_id", "recorded_at_utc"])

    op.create_table(
        "device_events",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("device_id", sa.BigInteger(), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=True),
        sa.Column("event_type", sa.String(60), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=True),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("occurred_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["device_id"], ["sensor_devices.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_de_device_time", "device_events", ["device_id", "occurred_at_utc"])

    op.create_table(
        "emergency_contacts",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("relationship_label", sa.String(60), nullable=False),
        sa.Column("phone_country_code", sa.String(10), nullable=False),
        sa.Column("phone_number", sa.String(30), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("priority_order", sa.Integer(), nullable=False),
        sa.Column("notify_sms", sa.Boolean(), nullable=False),
        sa.Column("notify_call", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ec_elderly", "emergency_contacts", ["elderly_id", "priority_order"])

    op.create_table(
        "emergency_alerts",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("device_id", sa.BigInteger(), nullable=True),
        sa.Column("triggered_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("alert_type", sa.String(50), nullable=False),
        sa.Column("trigger_source", sa.String(40), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("triggered_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("resolved_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["acknowledged_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["device_id"], ["sensor_devices.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ea_elderly_status", "emergency_alerts", ["elderly_id", "status", "triggered_at_utc"])

    op.create_table(
        "caregiver_tasks",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=False),
        sa.Column("caregiver_user_id", sa.BigInteger(), nullable=False),
        sa.Column("medication_log_id", sa.BigInteger(), nullable=True),
        sa.Column("appointment_id", sa.BigInteger(), nullable=True),
        sa.Column("emergency_alert_id", sa.BigInteger(), nullable=True),
        sa.Column("task_type", sa.String(50), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("due_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["caregiver_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["emergency_alert_id"], ["emergency_alerts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["medication_log_id"], ["medication_logs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_ct_caregiver_status", "caregiver_tasks", ["caregiver_user_id", "status"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("elderly_id", sa.BigInteger(), nullable=True),
        sa.Column("channel", sa.String(30), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("sent_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["elderly_id"], ["elderly_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_notif_user_read", "notifications", ["user_id", "is_read", "sent_at_utc"])


def downgrade() -> None:
    for tbl in [
        "notifications",
        "caregiver_tasks",
        "emergency_alerts",
        "emergency_contacts",
        "device_events",
        "health_readings",
        "sensor_devices",
        "appointments",
        "medical_records",
        "hospital_visits",
        "medicine_purchases",
        "medicine_inventory",
        "medication_logs",
        "medicine_schedules",
        "medicines",
        "consent_records",
        "caregiver_assignments",
        "family_access_permissions",
        "family_members",
        "elderly_profiles",
        "doctors",
        "rooms",
        "facilities",
    ]:
        op.drop_table(tbl)
