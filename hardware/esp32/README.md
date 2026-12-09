# AyuOrbit ESP32 Hardware & MQTT Integration

## Wiring & Electrical Safety
- Power ESP32 via regulated 5V USB / isolated low-voltage supply.
- **MAX30102** (Heart Rate / Estimated SpO2) & **MPU6050** (Experimental accelerometer/gyro tilt): I2C `SDA -> GPIO 21`, `SCL -> GPIO 22`, `3.3V`, `GND`.
- **Physical SOS Button**: `GPIO 13` to `GND` (`INPUT_PULLUP`).
- **Door Reed Switch**: `GPIO 14` to `GND`.
- **PIR Motion Sensor**: `GPIO 27` (`3.3V`/`5V` depending on module).
- **Automatic Night Light**: `GPIO 26` driving low-voltage DC LED or opto-isolated relay module. Never expose unisolated mains AC wiring in prototype setups.

## MQTT Topic Format
- Publish telemetry JSON to: `ayuorbit/devices/<DEVICE_UID>/telemetry`
- Backend bridge (`backend/iot/mqtt_bridge.py`) subscribes automatically when `MQTT_ENABLED=true` in `.env`, or accepts equivalent JSON over `POST /api/v1/iot/ingest` for HTTP/simulator testing.

## Disclaimers
- MAX30102 SpO2 & heart rate readings are **estimated wellness indicators** and not medical diagnoses.
- MPU6050 fall detection is **experimental** and cannot be guaranteed; always keep the physical and in-app SOS buttons accessible.
