# ESP32 Smart Access, Biometric, MQ-2 Gas & Buzzer Hub

A complete IoT smart access and air safety system featuring **Auto-Discovery on LAN**, dynamic `.env` configuration, **MQ-2 Gas / Smoke Sensor with Buzzer Alarm**, **Persistent Servo Door Locking**, and a real-time **FastAPI Web Dashboard**.

---

## 🌟 Key Updates

1. **Persistent Servo Door Locking**:
   - The 2-second auto-relock timer has been **completely removed**.
   - When unlocked (via Keypad PIN, Fingerprint scan, or Dashboard button), the servo rotates to **90° and STAYS UNLOCKED** until you explicitly lock it.
   - To lock the door: click **"Lock Door (0°)"** on the web dashboard, or press **`#`**, **`*`**, or **`D`** on the physical keypad!

2. **MQ-2 Gas & Smoke Sensor with Buzzer Alarm**:
   - **MQ-2 Analog Output** connected to **GPIO 34**.
   - **Buzzer** connected to **GPIO 21**.
   - Continuous real-time air quality monitoring with live gauge and ADC readings (0 - 4095).
   - When smoke or gas exceeds the safety threshold (`1400`), the ESP32 automatically activates the buzzer alarm and broadcasts a high-priority alert to the web dashboard.
   - Web dashboard includes **"Test Buzzer Chirp"** and **"Toggle Mute"** controls.

3. **Biometric Fingerprint Enrollment & Verification**:
   - Dedicated portal at **`/static/register_fingerprint.html`** to register new fingerprints (Name, Role, Finger).
   - Saved permanently in **`server/data/fingerprints.json`**.
   - Instant verification against enrolled fingerprints triggers the ESP32 `/unlock` route.

4. **All-in-One Single ESP32 Sketch (`esp32_smart_lock.ino`)**:
   - Connects to your WiFi or laptop mobile hotspot.
   - Automatically discovered by the Python server on UDP port `4210` and saves `ESP32_IP` into `server/.env`.

---

## 🔌 Hardware Wiring Diagram

| Component | Pin | ESP32 GPIO |
|:---------:|:---:|:----------:|
| **Keypad** | Rows 1, 2, 3, 4 | **GPIO 13, 12, 14, 27** |
| **Keypad** | Columns 1, 2, 3, 4 | **GPIO 26, 25, 33, 32** |
| **Servo** | PWM Signal (Yellow/Orange) | **GPIO 18** |
| **Servo** | VCC (Red) / GND (Brown) | **5V / VIN** and **GND** |
| **MQ-2 Sensor** | AOUT (Analog Out) | **GPIO 34** (ADC1_CH6) |
| **MQ-2 Sensor** | VCC / GND | **5V / VIN** and **GND** |
| **Buzzer** | Positive (+) | **GPIO 21** |
| **Buzzer** | Negative (-) | **GND** |

---

## 🚀 How to Run

1. **Flash the ESP32**:
   - Open [`esp32/esp32_smart_lock/esp32_smart_lock.ino`](file:///c:/Users/Admin/Desktop/GAS/esp32/esp32_smart_lock/esp32_smart_lock.ino) in Arduino IDE.
   - Update `WIFI_SSID` and `WIFI_PASSWORD` at the top of the file to match your WiFi or laptop hotspot.
   - Click Upload.
2. **Start the Python Backend Server**:
   - Double-click **`server/run.bat`** (or run `python run_server.py` in `server/venv`).
3. **Open the Dashboard**:
   - Navigate to **`http://localhost:8000`** in your browser.
   - **Servo Door**: Click Unlock to open (90°). It will stay open until you click Lock (0°).
   - **MQ-2 Gas Monitor**: Watch live gas/smoke levels and buzzer status in real-time.
   - **Keypad**: Press any key to see it highlight on screen live.
   - **Register Fingerprints**: Click `+ Register Finger 👆` in the navbar to enroll new users.
