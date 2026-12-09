# AyuOrbit System Architecture

**Tagline:** *"Care Beyond Distance. Connected Across Generations."*

## 1. Architectural Overview
AyuOrbit is a modular, multi-tenant, globally distributed elderly healthcare & family connection platform built on a clean layered architecture:

- **Presentation Layer (`frontend/`):** Responsive Progressive Web App (PWA) built with HTML5, CSS3, Bootstrap 5, Chart.js, and modular ES/Vanilla JavaScript. Role-dedicated views (`/elderly`, `/family`, `/caregiver`, `/doctor`, `/admin`) consume REST APIs and WebSockets.
- **API & Real-Time Layer (`backend/routers/`):** FastAPI application exposing versioned REST endpoints (`/api/v1/...`) and WebSocket channels (`/ws/...`) for live medication confirmations, health telemetry, and emergency SOS alerts.
- **Service & Domain Layer (`backend/services/`, `backend/automation/`, `backend/ai/`, `backend/iot/`):**
  - `auth_service.py`: Bcrypt password hashing, JWT access/refresh tokens, RBAC guards, password reset tokens.
  - `timezone_service.py` / `i18n`: All timestamps persisted in UTC (`DATETIME(6)`); localized at response/UI boundary using IANA timezones (`Asia/Kolkata`, `America/New_York`, etc.) and `en`/`te`/`hi` translation catalogs.
  - `medication_service.py` & `escalation_worker.py` (Phase 3-4): Strict confirmation states (`scheduled`, `self_confirmed`, `missed`, `unconfirmed`, `sensor_detected_access`), configurable reminder escalations, and non-auto-deducting inventory tracking.
  - `notification_service.py` (Phase 7): Pluggable adapters for WebSockets, FCM, Email (SMTP), SMS, and automated voice calls.
  - `mqtt_bridge.py` (Phase 8): Paho-MQTT subscriber/publisher for ESP32 (`MPU6050`, `MAX30102`, physical SOS button, motion/door/night-light sensors).
  - `ai/` (Phase 9): Rule-based health threshold alerts, scikit-learn anomaly/trend scoring, and guarded English/Telugu/Hindi voice assistant (strictly informational, zero diagnostic/prescribing claims).
- **Data Layer (`backend/models/`, `database/schema.sql`, `backend/alembic/`):** MySQL 8.0 (`InnoDB`, `utf8mb4`) managed through SQLAlchemy 2.0 ORM and Alembic migrations across 26 normalized domain tables plus `password_reset_tokens`.

## 2. Role-Based Access Control (RBAC)
1. `super_admin`: Platform-wide governance, facility creation, global user & role administration, audit logs.
2. `home_admin`: Old-age home facility & room management, elderly onboarding, caregiver shift & assignment management.
3. `elderly`: Simplified high-contrast UI, medication confirmation ("I HAVE TAKEN MY MEDICINE"), SOS trigger, voice assistant, own schedule & records.
4. `family`: Remote monitoring of authorized elderly profiles (subject to `family_access_permissions` & `consent_records`), medicine stock/expiry, dual-timezone views, appointments, alerts.
5. `guardian`: Legal/emergency decision-maker access similar to family with consent & emergency escalation privileges.
6. `caregiver`: Assigned elderly roster, medication follow-up resolution, daily care tasks, shift logs, emergency acknowledgement.
7. `doctor`: Authorized patient medical history, prescriptions, appointments, vitals trends (read/prescribe within authorized scope).

## 3. Global Timezone & Multilingual Strategy
- **Database Storage:** Every timestamp column stores UTC (`DATETIME(6)`).
- **User Preferences:** `users` stores `timezone` (IANA), `preferred_language` (`en`, `te`, `hi`), `country_code`, `date_format`, `currency_code`, and international `phone_country_code` + `phone_number`.
- **Dual-Time Display:** Events (e.g., medication confirmed at `02:30 UTC`) render simultaneously in the elderly profile's local timezone (e.g., `08:00 AM IST`) and the viewing family member's local timezone (e.g., `09:30 PM EST` / `10:30 PM EDT`).
- **Extensible i18n:** Flat/nested JSON dictionaries in `frontend/assets/i18n/{lang}.json` with fallback to `en`. Adding a new language requires only adding a JSON file and registering its code.

## 4. Security Architecture
- Passwords hashed with `bcrypt` (cost factor 12).
- Short-lived JWT access tokens + refresh tokens (`HS256`, configurable `SECRET_KEY`).
- Explicit role enforcement (`require_roles`) and object-level authorization (`elderly_id` permission checks via `family_access_permissions` & `caregiver_assignments`).
- Secure password reset tokens stored as SHA-256 digests with short expiration and single-use invalidation.
- Immutable `audit_logs` capturing authentication events, permission changes, record downloads, and emergency responses.
- Protected file uploads stored outside web root and served only via authorized FastAPI endpoints.

## 5. Phased Implementation Plan
- **Phase 1:** Project setup, MySQL schema & Alembic, authentication, registration, login, forgot/reset password, RBAC foundation, multilingual & timezone core, PWA landing & auth pages.
- **Phase 2:** Roles, elderly profiles, facilities/rooms, family access permissions, consent records.
- **Phase 3:** Smart medicine schedules, reminders, confirmation workflow, missed-dose tracking & escalation.
- **Phase 4:** Medicine inventory, purchase history, expiry & refill alerts.
- **Phase 5:** Medical records upload/download, hospital visits, doctor appointments.
- **Phase 6:** Full Family, Caregiver, Doctor & Admin dashboards with Chart.js analytics.
- **Phase 7:** Emergency SOS, WebSocket real-time alerts, FCM/Email/SMS/Call provider abstractions.
- **Phase 8:** ESP32 firmware sketches & MQTT smart-home / wearable telemetry bridge.
- **Phase 9:** Multilingual AI voice assistant & scikit-learn health trend analysis.
- **Phase 10:** End-to-end tests, security hardening, HTTPS & deployment guide.
