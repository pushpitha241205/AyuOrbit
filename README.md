# AyuOrbit

**Care Beyond Distance. Connected Across Generations.**

AI-Powered Elderly Care, Smart Health Monitoring, and Global Family Connection Platform.

- **GitHub Repository:** https://github.com/pushpitha241205/AyuOrbit
- **One-Click 24/7 Cloud Deploy:** https://render.com/deploy?repo=https://github.com/pushpitha241205/AyuOrbit

---

## Implemented Modules (Phases 1–10)
1. **Authentication, RBAC & Global Localization**:
   - 7 Roles: `super_admin`, `home_admin`, `elderly`, `family`, `guardian`, `caregiver`, `doctor`.
   - `bcrypt` password hashing, `HS256` JWT access/refresh tokens, SHA-256 single-use password reset tokens, immutable `audit_logs`.
   - UTC-first storage with dual-timezone conversion (`Asia/Kolkata` <-> `America/New_York`, `Europe/London`, etc.) and **English (`en`)**, **Telugu (`te`)**, and **Hindi (`hi`)** localization.
2. **Care Network, Profiles & Consent**:
   - Elderly profiles (multi-profile support per family account), facilities & rooms, doctors, caregiver shift assignments, granular `family_access_permissions`, and `consent_records`.
3. **Smart Medicine Management & Configurable Escalation**:
   - Prescriptions, daily schedules, large elderly button (`I HAVE TAKEN MY MEDICINE`), explicit separation of alarm dismissal (`unconfirmed`) from confirmed consumption (`self_confirmed` / `sensor_detected_access`), configurable reminder/caregiver/family/voice-call escalations, and caregiver resolution workflow.
4. **Inventory, Expiry & Refill Alerts**:
   - Purchase history, remaining tablets (deducted only on confirmed consumption or manual adjustment), refill thresholds, estimated finish dates, and expiry alerts.
5. **Medical Records & Doctor Appointments**:
   - Secure upload/download for blood reports, prescriptions, scans, and discharge summaries; hospital visit history; dual-timezone doctor appointments.
6. **Dedicated Role Dashboards**:
   - Responsive PWA portals for Elderly, Family/Guardian, Caregiver, Doctor, and Admin with Chart.js trends.
7. **Emergency SOS & Real-Time Notifications**:
   - Large in-app SOS button, emergency contacts, WebSocket real-time alerts (`/api/v1/ws/alerts`), caregiver acknowledge/resolve workflow, and configurable Email/FCM/SMS/Voice Call adapters.
8. **IoT Smart Home & Wearable Telemetry (`hardware/esp32/`)**:
   - ESP32 + Paho-MQTT bridge (`backend/iot/mqtt_bridge.py`) and HTTP simulator (`/api/v1/iot/ingest`) supporting MAX30102 estimated vitals, experimental MPU6050 fall alerts, physical SOS button, PIR motion/night-light, and door alerts.
9. **AI Health Trend Analysis & Multilingual Voice Assistant**:
   - Rule-based threshold alerts + Scikit-learn `IsolationForest` anomaly detection (informational wellness indicators only, never medical diagnoses).
   - English, Telugu, and Hindi voice assistant (`POST /api/v1/ai/voice-query` + browser Web Speech API) grounded in authorized records without prescribing or diagnosing.
10. **Automated Tests & Production Readiness**:
    - Comprehensive end-to-end `pytest` suite (`tests/`).

---

## Setup & Running Locally (Windows / PowerShell)

### 1. Environment Configuration
```powershell
Copy-Item .env.example .env
```
Edit `.env`:
- Set `DB_USER`, `DB_PASSWORD`, `DB_NAME=ayuorbit`.
- Generate a strong `SECRET_KEY` (64+ random characters).
- Optional external providers: `SMTP_*`, `FCM_SERVER_KEY`, `SMS_PROVIDER`, `VOICE_CALL_PROVIDER`, `MQTT_ENABLED=true`.

### 2. MySQL 8.0 Database & Migrations
```sql
CREATE DATABASE IF NOT EXISTS ayuorbit CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Run Alembic migrations and demonstration seed:
```powershell
alembic upgrade head
python -m backend.seed
```
*(Alternatively, import `database/schema.sql` and run `python -m backend.seed`.)*

### 3. Start the Server
```powershell
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```
Visit `http://127.0.0.1:8000/` (API docs: `http://127.0.0.1:8000/docs`).

### 4. Demo Accounts (Password: `DemoPass123`)
- `superadmin@ayuorbit.demo` (`super_admin`)
- `homeadmin@ayuorbit.demo` (`home_admin`)
- `savitri@ayuorbit.demo` (`elderly`, India IST, Telugu)
- `ananya@ayuorbit.demo` (`family`, USA EST/EDT, English)
- `guardian@ayuorbit.demo` (`guardian`, UK GMT/BST, Hindi)
- `caregiver@ayuorbit.demo` (`caregiver`, India IST, Hindi)
- `doctor@ayuorbit.demo` (`doctor`, India IST, English)

### 5. Run Automated Tests
```powershell
pytest -v
```

### 6. Permanent 24/7 Cloud Hosting (Mobile App Always Online)
Temporary local tunnels (`localhost.run`) rotate and stop whenever your PC sleeps or restarts. For **AyuOrbit** to work 24/7 like a regular mobile app from anywhere:
1. Push this folder (`e:\AyuOrbit`) to a GitHub repository.
2. Deploy on **Render.com** (Blueprint using [render.yaml](file:///e:/AyuOrbit/render.yaml)), **Railway**, or any Docker host using [Dockerfile](file:///e:/AyuOrbit/Dockerfile) / [Procfile](file:///e:/AyuOrbit/Procfile).
3. Open your permanent `https://your-ayuorbit-url` on your phone and tap **Install Mobile App** — it will stay online anytime (even when your PC is turned off).
4. Set `APP_ENV=production`, `APP_DEBUG=false`, a strong `SECRET_KEY`, and your `SMTP_*` credentials in the cloud provider's environment variables.
5. Keep `backend/uploads/` on persistent storage (or mount a volume) when running in production.
