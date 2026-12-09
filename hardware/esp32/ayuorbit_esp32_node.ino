/*
 * AyuOrbit ESP32 Low-Voltage Care & Smart Home Node
 * Sensors:
 *  - MAX30102 (I2C SDA=21, SCL=22) -> Heart Rate & Estimated SpO2
 *  - MPU6050 (I2C SDA=21, SCL=22) -> Experimental Tilt/Impact Detection
 *  - Physical SOS Pushbutton (GPIO 13, active LOW with internal pull-up)
 *  - PIR Motion Sensor (GPIO 27) & Door Reed Switch (GPIO 14)
 *  - Low-voltage 5V Opto-isolated Relay / LED Night Light (GPIO 26)
 *
 * SAFETY NOTICE:
 *  Use 3.3V/5V low-voltage DC power only. Any mains AC lighting must use a certified
 *  opto-isolated relay enclosure or smart DC LED strip.
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <Wire.h>

const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";
const char* MQTT_BROKER = "192.168.1.100";
const int MQTT_PORT = 1883;
const char* DEVICE_UID = "ESP32-ROOM104-DEMO";
const char* TELEMETRY_TOPIC = "ayuorbit/devices/ESP32-ROOM104-DEMO/telemetry";

const int PIN_SOS_BTN = 13;
const int PIN_DOOR_REED = 14;
const int PIN_NIGHT_LIGHT = 26;
const int PIN_PIR_MOTION = 27;

WiFiClient espClient;
PubSubClient mqttClient(espClient);

unsigned long lastTelemetryMs = 0;
bool lastSosState = HIGH;
bool lastDoorState = HIGH;

void connectWiFi() {
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
  }
}

void connectMQTT() {
  while (!mqttClient.connected()) {
    if (mqttClient.connect(DEVICE_UID)) {
      break;
    }
    delay(2000);
  }
}

void publishEvent(const char* eventType, const char* extraJson) {
  char payload[256];
  snprintf(payload, sizeof(payload),
           "{\"device_uid\":\"%s\",\"event_type\":\"%s\"%s}",
           DEVICE_UID, eventType, extraJson);
  mqttClient.publish(TELEMETRY_TOPIC, payload);
}

void setup() {
  Serial.begin(115200);
  Wire.begin(21, 22);
  pinMode(PIN_SOS_BTN, INPUT_PULLUP);
  pinMode(PIN_DOOR_REED, INPUT_PULLUP);
  pinMode(PIN_PIR_MOTION, INPUT);
  pinMode(PIN_NIGHT_LIGHT, OUTPUT);
  digitalWrite(PIN_NIGHT_LIGHT, LOW);

  connectWiFi();
  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
}

void loop() {
  if (!mqttClient.connected()) {
    connectMQTT();
  }
  mqttClient.loop();

  // Physical SOS button (always prioritized fallback)
  bool sosNow = digitalRead(PIN_SOS_BTN);
  if (lastSosState == HIGH && sosNow == LOW) {
    publishEvent("physical_sos_button", "");
    delay(300);
  }
  lastSosState = sosNow;

  // Door open sensor
  bool doorNow = digitalRead(PIN_DOOR_REED);
  if (lastDoorState == LOW && doorNow == HIGH) {
    publishEvent("door_opened", ",\"door_state\":\"open\"");
  }
  lastDoorState = doorNow;

  // Motion & automatic low-voltage night light
  if (digitalRead(PIN_PIR_MOTION) == HIGH) {
    digitalWrite(PIN_NIGHT_LIGHT, HIGH);
    publishEvent("night_light_auto", ",\"night_light_on\":true");
    delay(200);
  }

  // Periodic MAX30102 + MPU6050 summary every 30s (replace placeholders with library reads)
  if (millis() - lastTelemetryMs > 30000) {
    lastTelemetryMs = millis();
    float estHr = 74.0;
    float estSpo2 = 97.5;
    char extra[160];
    snprintf(extra, sizeof(extra),
             ",\"heart_rate_bpm\":%.1f,\"estimated_spo2_pct\":%.1f,\"activity_level\":\"resting\"",
             estHr, estSpo2);
    publishEvent("vitals", extra);
  }
}
