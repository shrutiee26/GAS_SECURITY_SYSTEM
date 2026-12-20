/*
  =============================================================================
  ESP32 Smart Access, Biometric, MQ-2 Gas & Buzzer Controller
  =============================================================================
  Features:
   - 4x4 Matrix Keypad with LIVE instant broadcast over UDP to Python Server
   - Persistent Servo Motor Door Mechanism:
       * When unlocked, it STAYS UNLOCKED (90°) until you explicitly lock it!
       * No auto-relock timeout.
   - MQ-2 Smoke & Gas Sensor (GPIO 34 Analog Input):
       * Continuous real-time air quality monitoring
       * Automatically sounds the Buzzer Alarm when smoke/gas exceeds threshold
       * Broadcasts live gas readings to Web Dashboard
   - Buzzer Alarm (GPIO 21):
       * Sounds automatically during gas leak / smoke detection
       * Can also be tested or muted remotely from Web Dashboard
   - HTTP REST API Server on ESP32 (Port 80):
       * GET/POST /unlock       -> Rotates servo to 90° and keeps it unlocked
       * GET/POST /lock         -> Rotates servo to 0° and locks door
       * GET      /status       -> Returns full system state (servo, gas, pin)
       * GET/POST /gas          -> Returns current MQ-2 gas reading & alarm
  status
       * GET/POST /buzzer/test  -> Tests buzzer alarm
       * GET/POST /buzzer/mute  -> Toggles buzzer mute
       * GET/POST /set_pin      -> Updates Master PIN
   - Auto-Discovery via UDP Broadcast (Port 4210) & mDNS ("esp32-lock.local")

  Required Arduino Libraries:
   1. Keypad (by Mark Stanley & Alexander Brevig)
   2. ESP32Servo (by Kevin Harrington)
  =============================================================================
*/

#include <ESP32Servo.h>
#include <ESPmDNS.h>
#include <Keypad.h>
#include <WebServer.h>
#include <WiFi.h>
#include <WiFiUdp.h>

// =============================================================================
// 1. DEFAULT WIFI SETTINGS (Connect laptop & ESP32 to this same WiFi / Hotspot)
// =============================================================================
const char *WIFI_SSID = "Mee"; // Set to your WiFi SSID or Laptop Hotspot Name
const char *WIFI_PASSWORD = "password"; // Set to your WiFi / Hotspot Password

// =============================================================================
// 2. HARDWARE PIN CONFIGURATION
// =============================================================================
// Keypad 4x4 Matrix Connections:
const byte ROWS = 4;
const byte COLS = 4;
byte rowPins[ROWS] = {13, 12, 14, 27};
byte colPins[COLS] = {26, 25, 33, 32};

char keys[ROWS][COLS] = {{'1', '2', '3', 'A'},
                         {'4', '5', '6', 'B'},
                         {'7', '8', '9', 'C'},
                         {'*', '0', '#', 'D'}};

Keypad keypad = Keypad(makeKeymap(keys), rowPins, colPins, ROWS, COLS);

// Servo Motor Configuration:
Servo myServo;
const int SERVO_PIN = 18;            // PWM pin for Servo
const int SERVO_LOCKED_ANGLE = 0;    // Locked (0 degrees)
const int SERVO_UNLOCKED_ANGLE = 90; // Unlocked (90 degrees)

// MQ-2 Gas Sensor, External LED & Buzzer Pins:
const int MQ2_PIN = 34;        // MQ-2 Analog AOUT pin (ADC1_CH6, GPIO 34)
const int BUZZER_PIN = 21;     // Buzzer Positive (+) pin (GPIO 21)
const int LED_PIN = 16;        // External LED indicator pin (GPIO 16)
const int ONBOARD_LED_PIN = 2; // Optional onboard LED indicator (GPIO 2)

// Gas threshold for alarm (ESP32 ADC is 12-bit: 0 to 4095)
// MQ-2 reads 300-800 in clean air (after warm-up). 1400 is a safe smoke/gas
// trigger.
int gasThreshold = 1400; // Trigger alarm if reading exceeds 1400

// =============================================================================
// 3. NETWORK & STATE VARIABLES
// =============================================================================
WebServer server(80);               // HTTP REST server on port 80
WiFiUDP udp;                        // UDP for Discovery & Live Streaming
const unsigned int UDP_PORT = 4210; // UDP Port
IPAddress broadcastIp(255, 255, 255, 255);

String currentPIN = "1234";
String enteredPIN = "";

// State
bool isDoorUnlocked =
    false;               // PERSISTENT: stays unlocked until explicitly locked!
bool isGasAlert = false; // True if MQ-2 reading >= threshold
bool isBuzzerMuted = false; // Manual mute toggle
int currentGasLevel = 0;    // Current raw gas reading

// Buzzer pulse tracking (non-blocking beep pattern during alarm)
unsigned long lastBuzzerToggle = 0;
bool buzzerPinState = false;
const unsigned long BUZZER_ON_MS = 250;  // Beep ON duration
const unsigned long BUZZER_OFF_MS = 350; // Beep OFF gap

unsigned long lastBeaconTime = 0;
unsigned long lastGasCheckTime = 0;
unsigned long lastWiFiCheck = 0;

// -----------------------------------------------------------------------------
// HELPER: Broadcast UDP Packet to LAN
// -----------------------------------------------------------------------------
void broadcastUdp(const String &payload) {
  udp.beginPacket(broadcastIp, UDP_PORT);
  udp.write((const uint8_t *)payload.c_str(), payload.length());
  udp.endPacket();
}

void sendDiscoveryBeacon() {
  String beacon =
      "{\"device\":\"esp32_smart_lock\",\"ip\":\"" + WiFi.localIP().toString() +
      "\",\"port\":80,\"state\":\"" + (isDoorUnlocked ? "UNLOCKED" : "LOCKED") +
      "\",\"gas_level\":" + String(currentGasLevel) +
      ",\"gas_alert\":" + (isGasAlert ? "true" : "false") +
      ",\"buzzer\":" + (digitalRead(BUZZER_PIN) == HIGH ? "true" : "false") +
      "}";
  broadcastUdp(beacon);
}

// -----------------------------------------------------------------------------
// ACTION: Unlock Servo (PERSISTENT - Stays open until explicitly locked)
// -----------------------------------------------------------------------------
void unlockDoor(const String &source) {
  myServo.write(SERVO_UNLOCKED_ANGLE);
  isDoorUnlocked = true;

  if (LED_PIN >= 0)
    digitalWrite(LED_PIN, HIGH);
  if (ONBOARD_LED_PIN >= 0)
    digitalWrite(ONBOARD_LED_PIN, HIGH);

  // Short welcome beep on Buzzer (GPIO 21) when door unlocks
  digitalWrite(BUZZER_PIN, HIGH);
  delay(120);
  digitalWrite(BUZZER_PIN, LOW);

  Serial.println("\n[DOOR] >>> UNLOCKED by " + source +
                 " (Rotated Servo to 90°, LED ON) <<<");

  String payload =
      "{\"event\":\"lock_status\",\"state\":\"UNLOCKED\",\"angle\":" +
      String(SERVO_UNLOCKED_ANGLE) + ",\"source\":\"" + source + "\"}";
  broadcastUdp(payload);
}

// -----------------------------------------------------------------------------
// ACTION: Lock Servo (Rotates back to 0 degrees)
// -----------------------------------------------------------------------------
void lockDoor(const String &source) {
  myServo.write(SERVO_LOCKED_ANGLE);
  isDoorUnlocked = false;

  if (LED_PIN >= 0)
    digitalWrite(LED_PIN, LOW);
  if (ONBOARD_LED_PIN >= 0)
    digitalWrite(ONBOARD_LED_PIN, LOW);

  Serial.println("\n[DOOR] >>> LOCKED by " + source +
                 " (Rotated Servo to 0°, LED OFF) <<<");

  String payload =
      "{\"event\":\"lock_status\",\"state\":\"LOCKED\",\"angle\":" +
      String(SERVO_LOCKED_ANGLE) + ",\"source\":\"" + source + "\"}";
  broadcastUdp(payload);
}

// -----------------------------------------------------------------------------
// MQ-2 GAS SENSOR & BUZZER MONITORING
// -----------------------------------------------------------------------------

// Non-blocking buzzer alarm pulse (call every loop tick while alert is active)
void handleBuzzerPulse() {
  if (isBuzzerMuted || !isGasAlert) {
    // Silence buzzer completely
    digitalWrite(BUZZER_PIN, LOW);
    buzzerPinState = false;
    return;
  }

  unsigned long now = millis();
  if (buzzerPinState) {
    // Currently ON: check if ON duration has elapsed
    if (now - lastBuzzerToggle >= BUZZER_ON_MS) {
      digitalWrite(BUZZER_PIN, LOW);
      buzzerPinState = false;
      lastBuzzerToggle = now;
    }
  } else {
    // Currently OFF: check if OFF gap has elapsed
    if (now - lastBuzzerToggle >= BUZZER_OFF_MS) {
      digitalWrite(BUZZER_PIN, HIGH);
      buzzerPinState = true;
      lastBuzzerToggle = now;
    }
  }
}

void checkGasSensor() {
  // Take 5 averaged samples to reduce ADC noise on GPIO 34
  long sum = 0;
  for (int i = 0; i < 5; i++) {
    sum += analogRead(MQ2_PIN);
    delay(2);
  }
  currentGasLevel = sum / 5;

  bool alertNow = (currentGasLevel >= gasThreshold);

  if (alertNow) {
    // CRITICAL REQUIREMENT: SHUT OFF SERVO MOTOR IMMEDIATELY WHEN GAS >= 1400!
    // Physically force servo to 0 degrees (LOCKED / GAS VALVE CLOSED)
    myServo.write(SERVO_LOCKED_ANGLE);
    
    // Turn off External LED (GPIO 16) and Onboard LED
    if (LED_PIN >= 0) digitalWrite(LED_PIN, LOW);
    if (ONBOARD_LED_PIN >= 0) digitalWrite(ONBOARD_LED_PIN, LOW);

    bool wasUnlocked = isDoorUnlocked;
    isDoorUnlocked = false;

    // Log & broadcast emergency shutoff event
    if (!isGasAlert || wasUnlocked) {
      Serial.printf("\n[MQ-2 ALERT] DANGER! Gas/Smoke level: %d >= %d! SERVO MOTOR AUTO-SHUTOFF (0 deg)!\n",
                    currentGasLevel, gasThreshold);
      String lockPayload =
          "{\"event\":\"lock_status\",\"state\":\"LOCKED\",\"angle\":" +
          String(SERVO_LOCKED_ANGLE) + ",\"source\":\"EMERGENCY GAS LEAK AUTO-SHUTOFF\"}";
      broadcastUdp(lockPayload);
    }
    isGasAlert = true;
  } else {
    if (isGasAlert) {
      Serial.printf("\n[MQ-2 SAFE] Gas level returned to safe: %d (below threshold %d)\n",
                    currentGasLevel, gasThreshold);
      // Reset buzzer pulse immediately when air is clear
      digitalWrite(BUZZER_PIN, LOW);
      buzzerPinState = false;
    }
    isGasAlert = false;
  }

  // Broadcast live gas telemetry to Web Dashboard via UDP
  String payload =
      "{\"event\":\"gas_reading\",\"gas_level\":" + String(currentGasLevel) +
      ",\"gas_alert\":" + (isGasAlert ? "true" : "false") +
      ",\"threshold\":" + String(gasThreshold) +
      ",\"buzzer\":" + (isGasAlert && !isBuzzerMuted ? "true" : "false") +
      ",\"buzzer_muted\":" + (isBuzzerMuted ? "true" : "false") +
      ",\"warmup\":false}";
  broadcastUdp(payload);
}

// =============================================================================
// HTTP REST ROUTE HANDLERS
// =============================================================================
void handleRoot() {
  server.send(200, "application/json",
              "{\"device\":\"esp32_smart_lock\",\"status\":\"online\"}");
}

void handleStatus() {
  String json =
      "{\"status\":\"ok\",\"ip\":\"" + WiFi.localIP().toString() +
      "\",\"state\":\"" + (isDoorUnlocked ? "UNLOCKED" : "LOCKED") +
      "\",\"angle\":" +
      String(isDoorUnlocked ? SERVO_UNLOCKED_ANGLE : SERVO_LOCKED_ANGLE) +
      ",\"gas_level\":" + String(currentGasLevel) +
      ",\"gas_alert\":" + (isGasAlert ? "true" : "false") +
      ",\"gas_threshold\":" + String(gasThreshold) +
      ",\"buzzer\":" + ((digitalRead(BUZZER_PIN) == HIGH) ? "true" : "false") +
      ",\"buzzer_muted\":" + (isBuzzerMuted ? "true" : "false") + "}";
  server.send(200, "application/json", json);
}

// Route: /unlock (Stays unlocked until explicitly locked!)
void handleUnlock() {
  // Prevent unlocking if gas leak / hazard is currently active!
  if (isGasAlert || currentGasLevel >= gasThreshold) {
    server.send(403, "application/json",
                "{\"status\":\"error\",\"message\":\"CANNOT UNLOCK: Gas leak / hazard detected! Resolve leak first.\",\"state\":\"LOCKED\",\"angle\":0}");
    return;
  }

  String source =
      server.hasArg("source") ? server.arg("source") : "Website API";
  unlockDoor(source);
  server.send(200, "application/json",
              "{\"status\":\"success\",\"message\":\"Door unlocked. Stays open "
              "until Lock is clicked.\",\"state\":\"UNLOCKED\",\"angle\":90}");
}

// Route: /lock (Rotates back to 0 degrees)
void handleLock() {
  String source =
      server.hasArg("source") ? server.arg("source") : "Website API";
  lockDoor(source);
  server.send(200, "application/json",
              "{\"status\":\"success\",\"message\":\"Door "
              "locked.\",\"state\":\"LOCKED\",\"angle\":0}");
}

// Route: /gas
void handleGas() {
  currentGasLevel = analogRead(MQ2_PIN);
  String json = "{\"gas_level\":" + String(currentGasLevel) +
                ",\"gas_alert\":" + (isGasAlert ? "true" : "false") +
                ",\"threshold\":" + String(gasThreshold) + ",\"buzzer\":" +
                (isGasAlert && !isBuzzerMuted ? "true" : "false") +
                ",\"buzzer_muted\":" + (isBuzzerMuted ? "true" : "false") +
                ",\"warmup\":false}";
  server.send(200, "application/json", json);
}

// Route: /buzzer/test
void handleBuzzerTest() {
  digitalWrite(BUZZER_PIN, HIGH);
  delay(350);
  digitalWrite(BUZZER_PIN, LOW);
  server.send(200, "application/json",
              "{\"status\":\"success\",\"message\":\"Buzzer tested\"}");
}

// Route: /buzzer/mute
void handleBuzzerMute() {
  isBuzzerMuted = !isBuzzerMuted;
  if (isBuzzerMuted)
    digitalWrite(BUZZER_PIN, LOW);
  String msg = isBuzzerMuted ? "Buzzer muted" : "Buzzer unmuted";
  server.send(200, "application/json",
              "{\"status\":\"success\",\"buzzer_muted\":" +
                  String(isBuzzerMuted ? "true" : "false") + ",\"message\":\"" +
                  msg + "\"}");
}

// Route: /set_pin?pin=5678
void handleSetPin() {
  if (server.hasArg("pin")) {
    currentPIN = server.arg("pin");
    server.send(200, "application/json",
                "{\"status\":\"success\",\"new_pin\":\"" + currentPIN + "\"}");
    broadcastUdp("{\"event\":\"pin_updated\",\"new_pin\":\"" + currentPIN +
                 "\"}");
  } else {
    server.send(
        400, "application/json",
        "{\"status\":\"error\",\"message\":\"Missing 'pin' parameter\"}");
  }
}

// =============================================================================
// SETUP
// =============================================================================
void setup() {
  Serial.begin(115200);

  // Initialize External LED (GPIO 16) and Onboard LED (GPIO 2)
  if (LED_PIN >= 0) {
    pinMode(LED_PIN, OUTPUT);
    digitalWrite(LED_PIN, LOW);
  }
  if (ONBOARD_LED_PIN >= 0) {
    pinMode(ONBOARD_LED_PIN, OUTPUT);
    digitalWrite(ONBOARD_LED_PIN, LOW);
  }

  // Initialize Buzzer (GPIO 21)
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);

  // Quick initial startup chirp to verify Buzzer works
  digitalWrite(BUZZER_PIN, HIGH);
  delay(80);
  digitalWrite(BUZZER_PIN, LOW);

  // Initialize MQ-2 Gas Sensor Analog Pin
  pinMode(MQ2_PIN, INPUT);

  // Initialize Servo
  myServo.setPeriodHertz(50);
  myServo.attach(SERVO_PIN, 500, 2400);
  myServo.write(SERVO_LOCKED_ANGLE);
  isDoorUnlocked = false;

  // Connect WiFi
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 25) {
    delay(400);
    Serial.print(".");
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n[WiFi] Connected! IP: " + WiFi.localIP().toString());
    if (MDNS.begin("esp32-lock")) {
      MDNS.addService("http", "tcp", 80);
    }
    udp.begin(UDP_PORT);
    sendDiscoveryBeacon();
  }

  // REST Routes
  server.on("/", HTTP_GET, handleRoot);
  server.on("/status", HTTP_GET, handleStatus);
  server.on("/unlock", HTTP_GET, handleUnlock);
  server.on("/unlock", HTTP_POST, handleUnlock);
  server.on("/lock", HTTP_GET, handleLock);
  server.on("/lock", HTTP_POST, handleLock);
  server.on("/gas", HTTP_GET, handleGas);
  server.on("/buzzer/test", HTTP_GET, handleBuzzerTest);
  server.on("/buzzer/mute", HTTP_GET, handleBuzzerMute);
  server.on("/buzzer/mute", HTTP_POST, handleBuzzerMute);
  server.on("/set_pin", HTTP_GET, handleSetPin);
  server.on("/set_pin", HTTP_POST, handleSetPin);

  server.begin();
  Serial.println("[HTTP] REST Server ready on port 80");
  Serial.println("[SYSTEM] Ready! Door stays unlocked until Lock is clicked. "
                 "MQ-2 Gas sensor active.");
}

// =============================================================================
// MAIN LOOP
// =============================================================================
void loop() {
  server.handleClient();

  // Run non-blocking buzzer pulse pattern if gas alarm is sounding
  handleBuzzerPulse();

  // NOTE: Auto-relock timer is completely removed per user requirement!
  // The door remains unlocked (90 deg) until explicitly locked!

  // 1. Periodically check MQ-2 Gas / Smoke Sensor & Buzzer (every 1 second)
  if (millis() - lastGasCheckTime > 1000) {
    lastGasCheckTime = millis();
    checkGasSensor();
  }

  // 2. Periodic Discovery Beacon (every 5 seconds)
  if (WiFi.status() == WL_CONNECTED && millis() - lastBeaconTime > 5000) {
    lastBeaconTime = millis();
    sendDiscoveryBeacon();
  }

  // 3. Respond to Python Discovery Ping ("DISCOVER_ESP32")
  int packetSize = udp.parsePacket();
  if (packetSize > 0) {
    char packetBuffer[128];
    int len = udp.read(packetBuffer, 127);
    if (len > 0) {
      packetBuffer[len] = '\0';
      if (strstr(packetBuffer, "DISCOVER_ESP32") != NULL) {
        sendDiscoveryBeacon();
      }
    }
  }

  // 4. Keypad Scanning
  char key = keypad.getKey();
  if (key) {
    Serial.print(key);

    if (key == '#') {
      // If door is currently UNLOCKED, pressing '#' toggles it back to LOCKED!
      if (isDoorUnlocked) {
        lockDoor("Keypad (# Lock)");
        enteredPIN = "";
      } else {
        // Door is locked: verify entered PIN to unlock
        if (enteredPIN == currentPIN) {
          if (isGasAlert || currentGasLevel >= gasThreshold) {
            broadcastUdp("{\"event\":\"pin_result\",\"status\":\"error\","
                         "\"message\":\"CANNOT UNLOCK: Gas hazard active (>1400 ADC)!\"}");
          } else {
            unlockDoor("Keypad (Valid PIN)");
            broadcastUdp("{\"event\":\"pin_result\",\"status\":\"success\","
                         "\"message\":\"Correct PIN entered\"}");
          }
        } else {
          broadcastUdp("{\"event\":\"pin_result\",\"status\":\"error\","
                       "\"message\":\"Wrong PIN entered\"}");
        }
        enteredPIN = "";
      }
    } else if (key == '*') {
      // Clear buffer or lock
      if (isDoorUnlocked) {
        lockDoor("Keypad (* Lock)");
      }
      enteredPIN = "";
      broadcastUdp(
          "{\"event\":\"pin_clear\",\"message\":\"Keypad PIN cleared\"}");
    } else if (key == 'D') {
      // 'D' is dedicated Lock/Unlock toggle key
      if (isDoorUnlocked) {
        lockDoor("Keypad (D Key)");
      } else {
        if (enteredPIN == currentPIN && !isGasAlert && currentGasLevel < gasThreshold) {
          unlockDoor("Keypad (Valid PIN)");
        }
      }
    } else if (key >= '0' && key <= '9') {
      if (enteredPIN.length() < 4)
        enteredPIN += key;
      broadcastUdp("{\"event\":\"key_press\",\"key\":\"" + String(key) +
                   "\",\"entered_length\":" + String(enteredPIN.length()) +
                   ",\"entered_pin\":\"" + enteredPIN + "\"}");
    } else {
      broadcastUdp("{\"event\":\"key_press\",\"key\":\"" + String(key) +
                   "\",\"entered_length\":" + String(enteredPIN.length()) +
                   "\"}");
    }
  }

  // 5. WiFi Reconnect
  if (WiFi.status() != WL_CONNECTED && millis() - lastWiFiCheck > 10000) {
    lastWiFiCheck = millis();
    WiFi.reconnect();
  }
}
