import os
import re
import json
import socket
import asyncio
from datetime import datetime
from typing import Optional, Dict, Any
import httpx

from app.state import state

ENV_FILE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
UDP_DISCOVERY_PORT = 4210

def get_esp32_ip_from_env() -> str:
    """Read ESP32_IP from .env file or environment variable."""
    if os.path.exists(ENV_FILE_PATH):
        try:
            with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("ESP32_IP="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
        except Exception as e:
            print(f"[ENV] Error reading .env: {e}")
    return os.environ.get("ESP32_IP", "")

def save_esp32_ip_to_env(ip: str):
    """Write or update ESP32_IP in .env file."""
    lines = []
    found = False
    if os.path.exists(ENV_FILE_PATH):
        try:
            with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception:
            lines = []

    new_lines = []
    for line in lines:
        if line.strip().startswith("ESP32_IP="):
            new_lines.append(f"ESP32_IP={ip}\n")
            found = True
        else:
            new_lines.append(line)

    if not found:
        new_lines.append(f"ESP32_IP={ip}\n")

    try:
        with open(ENV_FILE_PATH, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        print(f"[ENV] Successfully saved ESP32_IP={ip} to {ENV_FILE_PATH}")
    except Exception as e:
        print(f"[ENV] Error writing .env: {e}")

class ESP32DiscoveryManager:
    def __init__(self):
        self.esp32_ip = get_esp32_ip_from_env()
        if self.esp32_ip:
            state.esp32_ip = self.esp32_ip
            print(f"[DISCOVERY] Loaded initial ESP32 IP from .env: {self.esp32_ip}")

        self.running = False
        self.sock: Optional[socket.socket] = None

    def start(self):
        if self.running:
            return
        self.running = True
        asyncio.create_task(self._udp_listener_loop())
        asyncio.create_task(self._udp_beacon_loop())

    async def _udp_beacon_loop(self):
        """Periodically broadcast discovery ping to find ESP32 on the network."""
        broadcast_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        broadcast_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        broadcast_sock.setblocking(False)

        while self.running:
            try:
                ping_msg = b"DISCOVER_ESP32"
                broadcast_sock.sendto(ping_msg, ("255.255.255.255", UDP_DISCOVERY_PORT))
            except Exception:
                pass
            await asyncio.sleep(8)

    async def _udp_listener_loop(self):
        """Listen for UDP packets from ESP32 on port 4210."""
        loop = asyncio.get_running_loop()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        
        try:
            self.sock.bind(("", UDP_DISCOVERY_PORT))
            self.sock.setblocking(False)
            print(f"[UDP DISCOVERY] Listening for ESP32 on port {UDP_DISCOVERY_PORT}...")
        except Exception as e:
            print(f"[UDP DISCOVERY] Could not bind port {UDP_DISCOVERY_PORT}: {e}")
            return

        while self.running:
            try:
                data, addr = await loop.sock_recvfrom(self.sock, 2048)
                raw_text = data.decode("utf-8", errors="ignore").strip()
                await self._handle_packet(raw_text, addr)
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(0.1)

    async def _handle_packet(self, text: str, addr):
        try:
            data = json.loads(text)
        except Exception:
            return

        sender_ip = addr[0]

        # 1. Device Discovery Beacon
        if data.get("device") == "esp32_smart_lock":
            reported_ip = data.get("ip", sender_ip)
            if reported_ip != self.esp32_ip:
                print(f"[DISCOVERY] Found ESP32 at IP: {reported_ip} (Updated .env)")
                self.esp32_ip = reported_ip
                save_esp32_ip_to_env(reported_ip)
                
            state.esp32_ip = reported_ip
            state.esp32_connected = True
            state.last_seen = datetime.now().strftime("%H:%M:%S")

            await state.broadcast_to_clients({
                "type": "esp32_status",
                "connected": True,
                "ip": reported_ip,
                "last_seen": state.last_seen
            })

        # 2. Keypad Live Keypress streaming
        elif data.get("event") == "key_press":
            key = str(data.get("key", ""))
            length = data.get("entered_length", 0)
            pin_val = data.get("entered_pin")

            state.last_key = key
            state.last_key_time = datetime.now().strftime("%H:%M:%S")
            if pin_val is not None:
                state.pin_buffer = str(pin_val)

            log_entry = state.add_log(
                event_type="KEYPAD_KEY",
                message=f"Keypad button '{key}' pressed",
                source="ESP32 Keypad",
                status="info"
            )

            await state.broadcast_to_clients({
                "type": "key_press",
                "key": key,
                "entered_length": length,
                "entered_pin": state.pin_buffer,
                "masked_pin": "●" * len(state.pin_buffer),
                "source": "ESP32 Keypad",
                "log": log_entry
            })

        # 3. Keypad PIN Result
        elif data.get("event") == "pin_result":
            status = data.get("status", "info")
            msg = data.get("message", "PIN entered")
            source = data.get("source", "Keypad")
            state.pin_buffer = ""

            log_entry = state.add_log(
                event_type="PIN_VERIFY",
                message=msg,
                source=f"ESP32 {source}",
                status="success" if status == "success" else "error"
            )

            await state.broadcast_to_clients({
                "type": "pin_result",
                "status": status,
                "message": msg,
                "source": source,
                "log": log_entry
            })

        # 4. PIN Cleared
        elif data.get("event") == "pin_clear":
            state.pin_buffer = ""
            log_entry = state.add_log("PIN_CLEARED", "PIN buffer cleared", source="ESP32 Keypad", status="info")
            await state.broadcast_to_clients({
                "type": "pin_clear",
                "message": "PIN buffer cleared",
                "log": log_entry
            })

        # 5. Servo Lock Status (PERSISTENT: Stays until explicitly changed)
        elif data.get("event") == "lock_status":
            new_state = data.get("state", "LOCKED")
            angle = data.get("angle", 0)
            source = data.get("source", "Hardware")

            state.servo_state = new_state
            state.servo_angle = angle

            log_entry = state.add_log(
                event_type="SERVO_STATE",
                message=f"Servo {new_state} ({angle}°)",
                source=f"ESP32 ({source})",
                status="success" if new_state == "UNLOCKED" else "info"
            )

            await state.broadcast_to_clients({
                "type": "lock_status",
                "state": new_state,
                "angle": angle,
                "source": source,
                "log": log_entry
            })

        # 6. MQ-2 Gas & Buzzer Telemetry
        elif data.get("event") == "gas_reading":
            gas_val = data.get("gas_level", 0)
            threshold = data.get("threshold", 1400)
            # Gas alert triggers if ESP32 reported alert OR raw ADC reading is >= threshold
            gas_alert = data.get("gas_alert", False) or (gas_val >= threshold)
            buzzer = data.get("buzzer", False)
            muted = data.get("buzzer_muted", False)

            was_alert = state.gas_alert
            state.gas_level = gas_val
            state.gas_alert = gas_alert
            state.gas_threshold = threshold
            state.buzzer_active = buzzer
            state.buzzer_muted = muted

            # CRITICAL AUTOMATIC GAS SHUTOFF SAFETY INTERLOCK:
            # Whenever gas leakage is detected (gas_alert or reading >= threshold):
            # IMMEDIATELY SHUT OFF / LOCK THE SERVO MOTOR TO 0 DEGREES!
            if gas_alert:
                if state.servo_state != "LOCKED" or state.servo_angle != 0:
                    state.servo_state = "LOCKED"
                    state.servo_angle = 0
                    print(f"[AUTO-SHUTOFF] Gas reading {gas_val} >= {threshold}! Closing servo motor to 0°!")
                    asyncio.create_task(self.call_esp32("/lock", params={"source": "Emergency Gas Leak Auto-Shutoff"}))
                    auto_lock_log = state.add_log(
                        event_type="GAS_AUTO_SHUTOFF",
                        message=f"CRITICAL: Gas leakage detected ({gas_val} >= {threshold})! Servo motor turned OFF (0° Locked) automatically.",
                        source="Safety Interlock",
                        status="error"
                    )
                    await state.broadcast_to_clients({
                        "type": "lock_status",
                        "state": "LOCKED",
                        "angle": 0,
                        "source": "Emergency Gas Leak Auto-Shutoff",
                        "log": auto_lock_log
                    })

            # If alert transitioned to True, record critical warning log
            if gas_alert and not was_alert:
                log_entry = state.add_log(
                    event_type="GAS_SMOKE_ALERT",
                    message=f"DANGER: Smoke/Gas detected! Level: {gas_val} (Threshold: {threshold}) - Valve locked",
                    source="MQ-2 Sensor",
                    status="error"
                )
            elif not gas_alert and was_alert:
                log_entry = state.add_log(
                    event_type="GAS_SAFE",
                    message=f"Air quality normalized. Level: {gas_val}",
                    source="MQ-2 Sensor",
                    status="info"
                )
            else:
                log_entry = None

            await state.broadcast_to_clients({
                "type": "gas_reading",
                "gas_level": gas_val,
                "gas_alert": gas_alert,
                "threshold": threshold,
                "buzzer": buzzer,
                "buzzer_muted": muted,
                "log": log_entry
            })

    async def call_esp32(self, route: str, method: str = "GET", params: dict = None) -> Dict[str, Any]:
        """Dynamically calls an HTTP route on the discovered ESP32 IP address."""
        ip = self.esp32_ip or state.esp32_ip or get_esp32_ip_from_env()

        targets = []
        if ip:
            targets.append(f"http://{ip}")
        else:
            targets.append("http://esp32-lock.local")

        clean_route = "/" + route.lstrip("/")
        last_error = None

        async with httpx.AsyncClient(timeout=1.2) as client:
            for base_url in targets:
                url = f"{base_url}{clean_route}"
                try:
                    if method.upper() == "POST":
                        res = await client.post(url, params=params)
                    else:
                        res = await client.get(url, params=params)

                    if res.status_code == 200:
                        return {"success": True, "url": url, "response": res.json()}
                except Exception as e:
                    last_error = str(e)

        return {"success": False, "error": last_error or "ESP32 not reachable"}

discovery_manager = ESP32DiscoveryManager()


# --------------------------------------------------------------------------
# Background: Simulated Gas Weight Consumption Loop
# Runs every 60 s; drains weight when stove is on; detects leaks
# --------------------------------------------------------------------------
_prev_weight_for_leak: float = state.gas_weight_full
_prev_weight_time: float = 0.0

async def gas_weight_simulation_loop():
    """Consume gas weight every 60 s when stove is on, check for leaks, broadcast updates."""
    global _prev_weight_for_leak, _prev_weight_time
    import time
    from datetime import datetime

    TICK_SECONDS = 60          # Check every 60 seconds
    BURN_KG_PER_TICK = state.burn_rate_kg_hr / 60.0   # 0.35 / 60 ≈ 0.00583 kg / tick
    LEAK_THRESHOLD_KG = 0.5   # Drop more than this in one tick = leak
    LOW_GAS_PCT = 20           # Alert when below 20 %

    _prev_weight_for_leak = state.gas_weight
    _prev_weight_time = time.monotonic()

    while True:
        await asyncio.sleep(TICK_SECONDS)

        # --- Consume if stove is on ---
        if state.stove_active and state.gas_weight > 0:
            old_w = state.gas_weight
            state.gas_weight = max(0.0, round(state.gas_weight - BURN_KG_PER_TICK, 4))
            drop = old_w - state.gas_weight

            # Leak check: flag if drop is abnormally large
            if drop >= LEAK_THRESHOLD_KG:
                state.weight_leak_alert = True
                state.add_log(
                    "LEAK_DETECTED",
                    f"⚠ Possible gas leak! Dropped {drop:.3f} kg in 60 s. Locking servo valve!",
                    source="Weight Monitor",
                    status="error"
                )
                # Auto shutoff servo valve
                state.servo_state = "LOCKED"
                state.servo_angle = 0
                asyncio.create_task(discovery_manager.call_esp32("/lock", params={"source": "LPG Weight Leak Auto-Shutoff"}))
                await state.broadcast_to_clients({
                    "type": "lock_status",
                    "state": "LOCKED",
                    "angle": 0,
                    "source": "LPG Weight Leak Auto-Shutoff"
                })

        # --- Low gas warning ---
        pct = state.get_gas_percent()
        if pct < LOW_GAS_PCT and pct > 0:
            # Only log once when we first cross the threshold
            if not getattr(state, "_low_gas_warned", False):
                state._low_gas_warned = True
                state.add_log(
                    "LOW_GAS_WARNING",
                    f"⚠ Gas level low: {pct}% ({state.gas_weight:.2f} kg). Refill soon!",
                    source="Weight Monitor",
                    status="warning"
                )
        else:
            state._low_gas_warned = False

        # --- Append to daily history (once per day) ---
        today_label = datetime.now().strftime("%b %d")
        if not state.gas_weight_history or state.gas_weight_history[-1]["date"] != today_label:
            state.gas_weight_history.append({
                "date": today_label,
                "weight": round(state.gas_weight, 2),
                "percent": pct
            })
            state.gas_weight_history = state.gas_weight_history[-30:]

        # --- Broadcast live weight update to all dashboard clients ---
        await state.broadcast_to_clients({
            "type": "weight_update",
            "gas_weight": round(state.gas_weight, 3),
            "gas_percent": pct,
            "days_left": state.get_estimated_days_left(),
            "stove_active": state.stove_active,
            "weight_leak_alert": state.weight_leak_alert,
            "history": state.gas_weight_history
        })
