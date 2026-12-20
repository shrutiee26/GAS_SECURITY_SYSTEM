import asyncio
import json
from datetime import datetime, timedelta
from typing import Set, List, Dict, Any, Optional
from fastapi import WebSocket
from app.config import settings

class SystemState:
    def __init__(self):
        # Hardware & Connection State
        self.esp32_connected: bool = False
        self.esp32_ip: str = "Unknown"
        self.last_seen: Optional[str] = None
        
        # Servo & Lock State (PERSISTENT: Stays in position until explicitly toggled)
        self.servo_state: str = "LOCKED"  # "LOCKED" (0 deg) or "UNLOCKED" (90 deg)
        self.servo_angle: int = 0
        
        # MQ-2 Gas Sensor & Buzzer State
        self.gas_level: int = 0            # Raw ADC reading (0 - 4095)
        self.gas_alert: bool = False        # True if gas level exceeds threshold
        self.gas_threshold: int = 1400     # Threshold for gas detection alarm
        self.buzzer_active: bool = False    # Whether buzzer is currently sounding
        self.buzzer_muted: bool = False     # Manual mute toggle
        
        # Smart LPG Gas Cylinder Weight Tracking (Full = 15.3 kg)
        self.gas_weight_full: float = 15.3    # Full cylinder capacity requested by user: 15.3 kg
        self.gas_weight: float = 15.3         # Current weight in kg
        self.stove_active: bool = False       # Simulated cooking stove / burner state
        self.burn_rate_kg_hr: float = 0.35    # Simulated consumption rate when stove is on
        self.weight_leak_alert: bool = False  # Alert if abnormal rapid weight drop is detected
        
        # Initial 7-day historical consumption trend for the chart
        self.gas_weight_history: List[Dict[str, Any]] = self._init_sample_history()
        
        # Keypad & PIN State
        self.current_pin: str = settings.DEFAULT_PIN
        self.pin_buffer: str = ""
        self.last_key: Optional[str] = None
        self.last_key_time: Optional[str] = None
        
        # Activity History / Audit Log (last 100 entries)
        self.logs: List[Dict[str, Any]] = []
        
        # Connected WebSockets
        self.esp32_connections: Set[WebSocket] = set()
        self.client_connections: Set[WebSocket] = set()
        
        # Registered fingerprints database
        self.fingerprints: Dict[str, Dict[str, Any]] = dict(settings.AUTHORIZED_FINGERPRINTS)

    def _init_sample_history(self) -> List[Dict[str, Any]]:
        """Pre-populate a 7-day realistic weight consumption history leading up to 15.3 kg."""
        history = []
        now = datetime.now()
        weights = [15.3, 14.8, 14.2, 13.5, 12.8, 12.1, 15.3] # Last one refilled to 15.3
        for i, w in enumerate(weights):
            t = (now - timedelta(days=6-i)).strftime("%b %d")
            history.append({
                "date": t,
                "weight": round(w, 2),
                "percent": round((w / 15.3) * 100, 1)
            })
        return history

    def get_gas_percent(self) -> float:
        return max(0.0, min(100.0, round((self.gas_weight / self.gas_weight_full) * 100.0, 1)))

    def get_estimated_days_left(self) -> float:
        avg_daily_usage = 0.45  # approx 450g per day for an average household
        if self.gas_weight <= 0:
            return 0.0
        return round(self.gas_weight / avg_daily_usage, 1)

    def add_log(self, event_type: str, message: str, source: str = "System", status: str = "info") -> Dict[str, Any]:
        """Record an event with timestamp and keep the log bounded to 500 items."""
        now = datetime.now()
        now_time = now.strftime("%H:%M:%S")
        now_date = now.strftime("%Y-%m-%d")
        now_full = now.strftime("%Y-%m-%d %H:%M:%S")
        entry = {
            "id": len(self.logs) + 1,
            "timestamp": now_time,
            "date": now_date,
            "datetime": now_full,
            "type": event_type,
            "message": message,
            "source": source,
            "status": status,  # "info", "success", "warning", "error"
            "gas_weight": round(self.gas_weight, 2),
            "gas_level": self.gas_level,
            "servo_state": self.servo_state
        }
        self.logs.insert(0, entry)
        if len(self.logs) > 500:
            self.logs.pop()
        return entry

    def get_snapshot(self) -> Dict[str, Any]:
        """Return the current comprehensive system state for newly joined clients."""
        return {
            "type": "state_snapshot",
            "esp32_connected": self.esp32_connected,
            "esp32_ip": self.esp32_ip,
            "last_seen": self.last_seen,
            "servo_state": self.servo_state,
            "servo_angle": self.servo_angle,
            "gas_level": self.gas_level,
            "gas_alert": self.gas_alert,
            "gas_threshold": self.gas_threshold,
            "buzzer_active": self.buzzer_active,
            "buzzer_muted": self.buzzer_muted,
            "gas_weight": round(self.gas_weight, 2),
            "gas_weight_full": self.gas_weight_full,
            "gas_percent": self.get_gas_percent(),
            "days_left": self.get_estimated_days_left(),
            "stove_active": self.stove_active,
            "weight_leak_alert": self.weight_leak_alert,
            "gas_weight_history": self.gas_weight_history,
            "current_pin": self.current_pin,
            "pin_buffer_len": len(self.pin_buffer),
            "masked_pin": "●" * len(self.pin_buffer),
            "last_key": self.last_key,
            "fingerprints": self.fingerprints,
            "recent_logs": self.logs[:30],
        }

    async def broadcast_to_clients(self, message: Dict[str, Any]):
        """Broadcast JSON payload to all connected Web browser dashboards."""
        text = json.dumps(message)
        dead_sockets = set()
        for ws in self.client_connections:
            try:
                await ws.send_text(text)
            except Exception:
                dead_sockets.add(ws)
        self.client_connections -= dead_sockets

    async def send_to_esp32(self, command: Dict[str, Any]) -> bool:
        """Send a JSON command directly to connected ESP32 microcontrollers."""
        text = json.dumps(command)
        dead_sockets = set()
        sent = False
        for ws in self.esp32_connections:
            try:
                await ws.send_text(text)
                sent = True
            except Exception:
                dead_sockets.add(ws)
        self.esp32_connections -= dead_sockets
        return sent

state = SystemState()
