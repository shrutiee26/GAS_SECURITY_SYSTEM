# ESP32 Smart Access, Biometric, MQ-2 Gas & Buzzer Interface

The ESP32 firmware is in a **single, self-contained sketch**: [`esp32_smart_lock.ino`](file:///c:/Users/Admin/Desktop/GAS/esp32/esp32_smart_lock/esp32_smart_lock.ino).

---

## 📌 Complete Hardware Wiring Guide

### 1. 4x4 Matrix Keypad to ESP32
| Keypad Pin | Description | ESP32 GPIO |
|:----------:|:-----------:|:----------:|
| Pin 1      | Row 1       | **GPIO 13** |
| Pin 2      | Row 2       | **GPIO 12** |
| Pin 3      | Row 3       | **GPIO 14** |
| Pin 4      | Row 4       | **GPIO 27** |
| Pin 5      | Column 1    | **GPIO 26** |
| Pin 6      | Column 2    | **GPIO 25** |
| Pin 7      | Column 3    | **GPIO 33** |
| Pin 8      | Column 4    | **GPIO 32** |

---

### 2. Servo Motor (SG90 / MG90S / MG995)
| Wire Color | Signal | Connection |
|:----------:|:------:|:----------:|
| **Brown / Black** | GND | ESP32 **GND** |
| **Red** | VCC | ESP32 **VIN / 5V** (or external 5V) |
| **Yellow / Orange** | PWM Signal | **GPIO 18** |

> **Door Lock Behavior**: The servo is **persistent**. When you unlock via Keypad, Fingerprint, or Dashboard, it rotates to 90° and **STAYS UNLOCKED** until you explicitly lock it (by clicking Lock on dashboard or pressing `#`, `*`, or `D` on the keypad).

---

### 3. MQ-2 Gas & Smoke Sensor
| MQ-2 Sensor Pin | Description | ESP32 Connection |
|:---------------:|:-----------:|:----------------:|
| **VCC**         | Power       | **VIN / 5V** (MQ-2 heater requires 5V) |
| **GND**         | Ground      | ESP32 **GND** |
| **AOUT / AO**   | Analog Out  | **GPIO 34** (ADC1_CH6 Analog Input) |

---

### 4. Buzzer (Active or Passive Buzzer)
| Buzzer Pin | Signal | ESP32 Connection |
|:----------:|:------:|:----------------:|
| **Positive (+)** | Signal / Power | **GPIO 21** |
| **Negative (-)** | Ground | ESP32 **GND** |

> **Alarm Function**: When smoke or gas detected by MQ-2 exceeds the threshold (`1400`), the ESP32 automatically activates the buzzer alarm and broadcasts a real-time danger alert to the web dashboard.

---

## 🛠️ Required Arduino Libraries
In Arduino IDE, open **Tools -> Manage Libraries...** and install:
1. **Keypad** by *Mark Stanley, Alexander Brevig*
2. **ESP32Servo** by *Kevin Harrington*

*(WiFi, WiFiUdp, WebServer, and ESPmDNS are built directly into the official ESP32 Arduino Core)*.
