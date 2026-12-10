-- AyuOrbit MySQL 8.0 Normalized Database Schema
-- Charset: utf8mb4 | All timestamps stored in UTC

CREATE DATABASE IF NOT EXISTS ayuorbit
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE ayuorbit;

-- 1. roles
CREATE TABLE IF NOT EXISTS roles (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(50) NOT NULL UNIQUE,
  display_name VARCHAR(100) NOT NULL,
  description VARCHAR(255) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. users
CREATE TABLE IF NOT EXISTS users (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  role_id INT NOT NULL,
  full_name VARCHAR(150) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  phone_country_code VARCHAR(10) NOT NULL DEFAULT '+91',
  phone_number VARCHAR(30) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  preferred_language VARCHAR(10) NOT NULL DEFAULT 'en',
  country_code VARCHAR(5) NOT NULL DEFAULT 'IN',
  timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
  date_format VARCHAR(20) NOT NULL DEFAULT 'DD/MM/YYYY',
  currency_code VARCHAR(10) NOT NULL DEFAULT 'INR',
  profile_photo_url VARCHAR(500) NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  is_verified TINYINT(1) NOT NULL DEFAULT 0,
  last_login_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles(id),
  INDEX idx_users_role (role_id),
  INDEX idx_users_phone (phone_country_code, phone_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Password reset tokens (supporting secure Phase 1 forgot-password flow)
CREATE TABLE IF NOT EXISTS password_reset_tokens (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  token_hash CHAR(64) NOT NULL UNIQUE,
  expires_at DATETIME(6) NOT NULL,
  used_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_prt_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_prt_user (user_id),
  INDEX idx_prt_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Email 6-digit OTP verification codes
CREATE TABLE IF NOT EXISTS email_verification_codes (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  code_hash CHAR(64) NOT NULL,
  expires_at DATETIME(6) NOT NULL,
  used_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_evc_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_evc_user (user_id),
  INDEX idx_evc_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. facilities
CREATE TABLE IF NOT EXISTS facilities (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(200) NOT NULL,
  registration_number VARCHAR(100) NULL,
  address TEXT NOT NULL,
  city VARCHAR(100) NOT NULL,
  state VARCHAR(100) NULL,
  country_code VARCHAR(5) NOT NULL DEFAULT 'IN',
  timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
  phone VARCHAR(40) NOT NULL,
  email VARCHAR(255) NULL,
  admin_user_id BIGINT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_facilities_admin FOREIGN KEY (admin_user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_facilities_country (country_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. rooms
CREATE TABLE IF NOT EXISTS rooms (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  facility_id BIGINT NOT NULL,
  room_number VARCHAR(50) NOT NULL,
  floor VARCHAR(30) NULL,
  wing VARCHAR(50) NULL,
  capacity INT NOT NULL DEFAULT 1,
  is_occupied TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_rooms_facility FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE CASCADE,
  UNIQUE KEY uq_facility_room (facility_id, room_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. doctors
CREATE TABLE IF NOT EXISTS doctors (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NULL,
  full_name VARCHAR(150) NOT NULL,
  specialization VARCHAR(150) NULL,
  hospital_name VARCHAR(200) NULL,
  license_number VARCHAR(100) NULL,
  phone VARCHAR(40) NULL,
  email VARCHAR(255) NULL,
  country_code VARCHAR(5) NOT NULL DEFAULT 'IN',
  timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_doctors_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. elderly_profiles
CREATE TABLE IF NOT EXISTS elderly_profiles (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NULL,
  facility_id BIGINT NULL,
  room_id BIGINT NULL,
  primary_doctor_id BIGINT NULL,
  full_name VARCHAR(150) NOT NULL,
  date_of_birth DATE NULL,
  age INT NULL,
  gender VARCHAR(30) NULL,
  profile_photo_url VARCHAR(500) NULL,
  blood_group VARCHAR(10) NULL,
  address TEXT NULL,
  city VARCHAR(100) NULL,
  country_code VARCHAR(5) NOT NULL DEFAULT 'IN',
  timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
  preferred_language VARCHAR(10) NOT NULL DEFAULT 'en',
  contact_phone VARCHAR(40) NULL,
  allergies TEXT NULL,
  medical_conditions TEXT NULL,
  medical_history TEXT NULL,
  living_situation VARCHAR(50) NOT NULL DEFAULT 'alone',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_ep_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
  CONSTRAINT fk_ep_facility FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE SET NULL,
  CONSTRAINT fk_ep_room FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE SET NULL,
  CONSTRAINT fk_ep_doctor FOREIGN KEY (primary_doctor_id) REFERENCES doctors(id) ON DELETE SET NULL,
  INDEX idx_ep_user (user_id),
  INDEX idx_ep_facility (facility_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. family_members
CREATE TABLE IF NOT EXISTS family_members (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  elderly_id BIGINT NOT NULL,
  relationship_type VARCHAR(50) NOT NULL,
  is_primary_contact TINYINT(1) NOT NULL DEFAULT 0,
  is_guardian TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_fm_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_fm_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  UNIQUE KEY uq_family_elderly (user_id, elderly_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. family_access_permissions
CREATE TABLE IF NOT EXISTS family_access_permissions (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  family_member_id BIGINT NOT NULL,
  elderly_id BIGINT NOT NULL,
  can_view_medications TINYINT(1) NOT NULL DEFAULT 1,
  can_manage_medications TINYINT(1) NOT NULL DEFAULT 0,
  can_view_medical_records TINYINT(1) NOT NULL DEFAULT 1,
  can_upload_medical_records TINYINT(1) NOT NULL DEFAULT 0,
  can_view_vitals TINYINT(1) NOT NULL DEFAULT 1,
  can_receive_sos TINYINT(1) NOT NULL DEFAULT 1,
  can_manage_appointments TINYINT(1) NOT NULL DEFAULT 1,
  granted_by_user_id BIGINT NULL,
  granted_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  revoked_at DATETIME(6) NULL,
  CONSTRAINT fk_fap_fm FOREIGN KEY (family_member_id) REFERENCES family_members(id) ON DELETE CASCADE,
  CONSTRAINT fk_fap_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_fap_granted_by FOREIGN KEY (granted_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
  UNIQUE KEY uq_fap_fm_elderly (family_member_id, elderly_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. caregiver_assignments
CREATE TABLE IF NOT EXISTS caregiver_assignments (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  caregiver_user_id BIGINT NOT NULL,
  elderly_id BIGINT NOT NULL,
  facility_id BIGINT NULL,
  shift_name VARCHAR(50) NULL,
  shift_start_time TIME NULL,
  shift_end_time TIME NULL,
  is_primary TINYINT(1) NOT NULL DEFAULT 0,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  assigned_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  ended_at DATETIME(6) NULL,
  CONSTRAINT fk_ca_caregiver FOREIGN KEY (caregiver_user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_ca_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_ca_facility FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE SET NULL,
  INDEX idx_ca_caregiver (caregiver_user_id, is_active),
  INDEX idx_ca_elderly (elderly_id, is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. medicines
CREATE TABLE IF NOT EXISTS medicines (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  elderly_id BIGINT NOT NULL,
  doctor_id BIGINT NULL,
  created_by_user_id BIGINT NULL,
  name VARCHAR(200) NOT NULL,
  dosage VARCHAR(100) NOT NULL,
  form_type VARCHAR(50) NOT NULL DEFAULT 'tablet',
  quantity_per_strip INT NOT NULL DEFAULT 10,
  daily_frequency INT NOT NULL DEFAULT 1,
  food_instruction VARCHAR(30) NOT NULL DEFAULT 'after_food',
  start_date DATE NOT NULL,
  end_date DATE NULL,
  medicine_image_url VARCHAR(500) NULL,
  prescription_attachment_url VARCHAR(500) NULL,
  notes TEXT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_med_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_med_doctor FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE SET NULL,
  CONSTRAINT fk_med_creator FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_med_elderly (elderly_id, is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. medicine_schedules
CREATE TABLE IF NOT EXISTS medicine_schedules (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  medicine_id BIGINT NOT NULL,
  elderly_id BIGINT NOT NULL,
  scheduled_time_local TIME NOT NULL,
  timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
  dosage_units DECIMAL(6,2) NOT NULL DEFAULT 1.00,
  first_reminder_offset_min INT NOT NULL DEFAULT 0,
  second_reminder_offset_min INT NOT NULL DEFAULT 15,
  caregiver_escalate_min INT NOT NULL DEFAULT 30,
  family_escalate_min INT NOT NULL DEFAULT 45,
  voice_call_escalate_min INT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_ms_medicine FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE CASCADE,
  CONSTRAINT fk_ms_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  INDEX idx_ms_elderly (elderly_id, is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. medication_logs
CREATE TABLE IF NOT EXISTS medication_logs (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  schedule_id BIGINT NOT NULL,
  medicine_id BIGINT NOT NULL,
  elderly_id BIGINT NOT NULL,
  scheduled_for_utc DATETIME(6) NOT NULL,
  status VARCHAR(40) NOT NULL DEFAULT 'scheduled',
  confirmed_at_utc DATETIME(6) NULL,
  confirmed_by_user_id BIGINT NULL,
  confirmation_method VARCHAR(40) NULL,
  alarm_dismissed_at_utc DATETIME(6) NULL,
  escalation_level INT NOT NULL DEFAULT 0,
  caregiver_acknowledged_at_utc DATETIME(6) NULL,
  caregiver_user_id BIGINT NULL,
  resolution_notes TEXT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_ml_schedule FOREIGN KEY (schedule_id) REFERENCES medicine_schedules(id) ON DELETE CASCADE,
  CONSTRAINT fk_ml_medicine FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE CASCADE,
  CONSTRAINT fk_ml_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_ml_confirmed_by FOREIGN KEY (confirmed_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
  CONSTRAINT fk_ml_caregiver FOREIGN KEY (caregiver_user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_ml_elderly_date (elderly_id, scheduled_for_utc),
  INDEX idx_ml_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. medicine_inventory
CREATE TABLE IF NOT EXISTS medicine_inventory (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  medicine_id BIGINT NOT NULL UNIQUE,
  elderly_id BIGINT NOT NULL,
  total_purchased INT NOT NULL DEFAULT 0,
  remaining_quantity DECIMAL(8,2) NOT NULL DEFAULT 0.00,
  refill_threshold INT NOT NULL DEFAULT 5,
  latest_purchase_date DATE NULL,
  expiry_date DATE NULL,
  estimated_finish_date DATE NULL,
  low_stock_alert_sent TINYINT(1) NOT NULL DEFAULT 0,
  expiry_alert_sent TINYINT(1) NOT NULL DEFAULT 0,
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_mi_medicine FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE CASCADE,
  CONSTRAINT fk_mi_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  INDEX idx_mi_elderly (elderly_id),
  INDEX idx_mi_expiry (expiry_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. medicine_purchases
CREATE TABLE IF NOT EXISTS medicine_purchases (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  inventory_id BIGINT NOT NULL,
  medicine_id BIGINT NOT NULL,
  elderly_id BIGINT NOT NULL,
  quantity_added INT NOT NULL,
  strips_count INT NULL,
  purchase_date DATE NOT NULL,
  expiry_date DATE NULL,
  cost_amount DECIMAL(10,2) NULL,
  currency_code VARCHAR(10) NOT NULL DEFAULT 'INR',
  pharmacy_name VARCHAR(200) NULL,
  recorded_by_user_id BIGINT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_mp_inv FOREIGN KEY (inventory_id) REFERENCES medicine_inventory(id) ON DELETE CASCADE,
  CONSTRAINT fk_mp_med FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE CASCADE,
  CONSTRAINT fk_mp_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_mp_user FOREIGN KEY (recorded_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. hospital_visits
CREATE TABLE IF NOT EXISTS hospital_visits (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  elderly_id BIGINT NOT NULL,
  doctor_id BIGINT NULL,
  hospital_name VARCHAR(200) NOT NULL,
  doctor_name VARCHAR(150) NULL,
  visit_date DATE NOT NULL,
  visit_type VARCHAR(50) NOT NULL DEFAULT 'outpatient',
  diagnosis_summary TEXT NULL,
  discharge_notes TEXT NULL,
  follow_up_date DATE NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_hv_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_hv_doctor FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE SET NULL,
  INDEX idx_hv_elderly (elderly_id, visit_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. medical_records
CREATE TABLE IF NOT EXISTS medical_records (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  elderly_id BIGINT NOT NULL,
  hospital_visit_id BIGINT NULL,
  doctor_id BIGINT NULL,
  uploaded_by_user_id BIGINT NULL,
  report_type VARCHAR(60) NOT NULL,
  title VARCHAR(200) NOT NULL,
  hospital_name VARCHAR(200) NULL,
  doctor_name VARCHAR(150) NULL,
  visit_date DATE NULL,
  follow_up_date DATE NULL,
  file_path VARCHAR(500) NOT NULL,
  file_mime_type VARCHAR(100) NULL,
  file_size_bytes BIGINT NULL,
  notes TEXT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_mr_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_mr_visit FOREIGN KEY (hospital_visit_id) REFERENCES hospital_visits(id) ON DELETE SET NULL,
  CONSTRAINT fk_mr_doctor FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE SET NULL,
  CONSTRAINT fk_mr_user FOREIGN KEY (uploaded_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_mr_elderly (elderly_id, visit_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. appointments
CREATE TABLE IF NOT EXISTS appointments (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  elderly_id BIGINT NOT NULL,
  doctor_id BIGINT NULL,
  created_by_user_id BIGINT NULL,
  doctor_name VARCHAR(150) NOT NULL,
  hospital_name VARCHAR(200) NOT NULL,
  appointment_at_utc DATETIME(6) NOT NULL,
  timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
  reason TEXT NOT NULL,
  status VARCHAR(40) NOT NULL DEFAULT 'scheduled',
  follow_up_date DATE NULL,
  notes TEXT NULL,
  reminder_sent TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_appt_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_appt_doctor FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE SET NULL,
  CONSTRAINT fk_appt_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_appt_elderly_time (elderly_id, appointment_at_utc)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 18. sensor_devices
CREATE TABLE IF NOT EXISTS sensor_devices (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  device_uid VARCHAR(100) NOT NULL UNIQUE,
  elderly_id BIGINT NULL,
  facility_id BIGINT NULL,
  room_id BIGINT NULL,
  device_name VARCHAR(150) NOT NULL,
  device_type VARCHAR(60) NOT NULL,
  mqtt_topic VARCHAR(200) NULL,
  firmware_version VARCHAR(40) NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'offline',
  last_seen_at_utc DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_sd_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE SET NULL,
  CONSTRAINT fk_sd_facility FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE SET NULL,
  CONSTRAINT fk_sd_room FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 19. health_readings
CREATE TABLE IF NOT EXISTS health_readings (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  elderly_id BIGINT NOT NULL,
  device_id BIGINT NULL,
  heart_rate_bpm DECIMAL(5,2) NULL,
  estimated_spo2_pct DECIMAL(5,2) NULL,
  temperature_c DECIMAL(5,2) NULL,
  activity_level VARCHAR(40) NULL,
  step_count INT NULL,
  is_estimated TINYINT(1) NOT NULL DEFAULT 1,
  is_anomalous TINYINT(1) NOT NULL DEFAULT 0,
  source VARCHAR(40) NOT NULL DEFAULT 'manual',
  recorded_at_utc DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_hr_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_hr_device FOREIGN KEY (device_id) REFERENCES sensor_devices(id) ON DELETE SET NULL,
  INDEX idx_hr_elderly_time (elderly_id, recorded_at_utc)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 20. device_events
CREATE TABLE IF NOT EXISTS device_events (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  device_id BIGINT NOT NULL,
  elderly_id BIGINT NULL,
  event_type VARCHAR(60) NOT NULL,
  payload_json JSON NULL,
  severity VARCHAR(20) NOT NULL DEFAULT 'info',
  occurred_at_utc DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_de_device FOREIGN KEY (device_id) REFERENCES sensor_devices(id) ON DELETE CASCADE,
  CONSTRAINT fk_de_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE SET NULL,
  INDEX idx_de_device_time (device_id, occurred_at_utc)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 21. emergency_contacts
CREATE TABLE IF NOT EXISTS emergency_contacts (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  elderly_id BIGINT NOT NULL,
  full_name VARCHAR(150) NOT NULL,
  relationship_label VARCHAR(60) NOT NULL,
  phone_country_code VARCHAR(10) NOT NULL DEFAULT '+91',
  phone_number VARCHAR(30) NOT NULL,
  email VARCHAR(255) NULL,
  priority_order INT NOT NULL DEFAULT 1,
  notify_sms TINYINT(1) NOT NULL DEFAULT 1,
  notify_call TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_ec_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  INDEX idx_ec_elderly (elderly_id, priority_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 22. emergency_alerts
CREATE TABLE IF NOT EXISTS emergency_alerts (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  elderly_id BIGINT NOT NULL,
  device_id BIGINT NULL,
  triggered_by_user_id BIGINT NULL,
  alert_type VARCHAR(50) NOT NULL,
  trigger_source VARCHAR(40) NOT NULL DEFAULT 'in_app_sos',
  severity VARCHAR(20) NOT NULL DEFAULT 'critical',
  status VARCHAR(30) NOT NULL DEFAULT 'active',
  message TEXT NULL,
  triggered_at_utc DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  acknowledged_at_utc DATETIME(6) NULL,
  acknowledged_by_user_id BIGINT NULL,
  resolved_at_utc DATETIME(6) NULL,
  resolved_by_user_id BIGINT NULL,
  resolution_notes TEXT NULL,
  CONSTRAINT fk_ea_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_ea_device FOREIGN KEY (device_id) REFERENCES sensor_devices(id) ON DELETE SET NULL,
  CONSTRAINT fk_ea_trigger_user FOREIGN KEY (triggered_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
  CONSTRAINT fk_ea_ack_user FOREIGN KEY (acknowledged_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
  CONSTRAINT fk_ea_res_user FOREIGN KEY (resolved_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_ea_elderly_status (elderly_id, status, triggered_at_utc)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 23. caregiver_tasks
CREATE TABLE IF NOT EXISTS caregiver_tasks (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  elderly_id BIGINT NOT NULL,
  caregiver_user_id BIGINT NOT NULL,
  medication_log_id BIGINT NULL,
  appointment_id BIGINT NULL,
  emergency_alert_id BIGINT NULL,
  task_type VARCHAR(50) NOT NULL,
  title VARCHAR(200) NOT NULL,
  description TEXT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'pending',
  due_at_utc DATETIME(6) NULL,
  completed_at_utc DATETIME(6) NULL,
  notes TEXT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_ct_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_ct_caregiver FOREIGN KEY (caregiver_user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_ct_med_log FOREIGN KEY (medication_log_id) REFERENCES medication_logs(id) ON DELETE SET NULL,
  CONSTRAINT fk_ct_appt FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL,
  CONSTRAINT fk_ct_alert FOREIGN KEY (emergency_alert_id) REFERENCES emergency_alerts(id) ON DELETE SET NULL,
  INDEX idx_ct_caregiver_status (caregiver_user_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 24. notifications
CREATE TABLE IF NOT EXISTS notifications (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  elderly_id BIGINT NULL,
  channel VARCHAR(30) NOT NULL DEFAULT 'in_app',
  category VARCHAR(50) NOT NULL,
  title VARCHAR(200) NOT NULL,
  body TEXT NOT NULL,
  metadata_json JSON NULL,
  is_read TINYINT(1) NOT NULL DEFAULT 0,
  sent_at_utc DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  read_at_utc DATETIME(6) NULL,
  CONSTRAINT fk_notif_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_notif_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE SET NULL,
  INDEX idx_notif_user_read (user_id, is_read, sent_at_utc)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 25. consent_records
CREATE TABLE IF NOT EXISTS consent_records (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  elderly_id BIGINT NOT NULL,
  granted_to_user_id BIGINT NOT NULL,
  consent_type VARCHAR(60) NOT NULL,
  granted_by_user_id BIGINT NULL,
  is_granted TINYINT(1) NOT NULL DEFAULT 1,
  notes TEXT NULL,
  granted_at_utc DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  revoked_at_utc DATETIME(6) NULL,
  CONSTRAINT fk_cr_elderly FOREIGN KEY (elderly_id) REFERENCES elderly_profiles(id) ON DELETE CASCADE,
  CONSTRAINT fk_cr_to_user FOREIGN KEY (granted_to_user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_cr_by_user FOREIGN KEY (granted_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_cr_elderly (elderly_id, is_granted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 26. audit_logs
CREATE TABLE IF NOT EXISTS audit_logs (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NULL,
  action VARCHAR(100) NOT NULL,
  resource_type VARCHAR(80) NOT NULL,
  resource_id VARCHAR(64) NULL,
  ip_address VARCHAR(64) NULL,
  user_agent VARCHAR(255) NULL,
  details_json JSON NULL,
  created_at_utc DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_al_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_al_user_time (user_id, created_at_utc),
  INDEX idx_al_action (action)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
