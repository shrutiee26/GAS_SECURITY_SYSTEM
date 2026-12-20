import asyncio
import csv
import io
from datetime import datetime
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.state import state
from app.config import settings
from app.discovery import discovery_manager, get_esp32_ip_from_env
from app.fingerprint_store import fingerprint_store

router = APIRouter(prefix="/api", tags=["API Endpoints"])

# --------------------------------------------------------------------------
# Request Models
# --------------------------------------------------------------------------
class FingerprintRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=50, description="Full name of the user to register")
    role: str = Field("Member", description="Role: Administrator, Member, Security, Guest")
    finger: str = Field("Right Index", description="Finger scanned: Right Thumb, Right Index, Left Index, etc.")
    auth_mode: str = Field("biometric", description="Auth mode: 'biometric', 'webauthn', 'optical'")
    credential_id: Optional[str] = Field(None, description="Hardware laptop biometric credential ID")

class FingerprintVerifyRequest(BaseModel):
    fingerprint_id: str = Field(..., description="ID or token of the scanned fingerprint (e.g. 'fp_admin')")
    user_name: Optional[str] = Field(None, description="Optional friendly name")
    auth_mode: str = Field("biometric", description="Auth mode: 'biometric', 'webauthn', or 'scanner'")

class ServoControlRequest(BaseModel):
    source: str = "Web Dashboard"

class PinUpdateRequest(BaseModel):
    new_pin: str = Field(..., min_length=4, max_length=8)

class KeypadSimulateRequest(BaseModel):
    key: str = Field(..., min_length=1, max_length=1)

# --------------------------------------------------------------------------
# 1. Fingerprint Registration Endpoint
# --------------------------------------------------------------------------
@router.post("/fingerprint/register")
async def register_fingerprint(req: FingerprintRegisterRequest):
    new_user = fingerprint_store.register(
        name=req.name,
        role=req.role,
        finger=req.finger,
        auth_mode=req.auth_mode,
        credential_id=req.credential_id
    )

    log_entry = state.add_log(
        event_type="FINGERPRINT_REGISTERED",
        message=f"New fingerprint registered: {new_user['name']} ({new_user['finger']}) - ID: {new_user['id']}",
        source="Registration Portal",
        status="success"
    )

    all_prints = fingerprint_store.get_all()
    await state.broadcast_to_clients({
        "type": "fingerprint_list_updated",
        "fingerprints": all_prints,
        "new_user": new_user,
        "log": log_entry
    })

    return {
        "status": "success",
        "message": f"Fingerprint successfully registered for {new_user['name']}.",
        "user": new_user
    }

# --------------------------------------------------------------------------
# 2. Fingerprint List & Management Endpoints
# --------------------------------------------------------------------------
@router.get("/fingerprint/list")
@router.get("/fingerprint/users")
async def list_fingerprints():
    all_prints = fingerprint_store.get_all()
    return {"status": "success", "users": all_prints, "count": len(all_prints)}

@router.delete("/fingerprint/{fp_id}")
async def delete_fingerprint(fp_id: str):
    target = fingerprint_store.find_by_id(fp_id)
    if not target:
        raise HTTPException(status_code=404, detail=f"Fingerprint profile '{fp_id}' not found.")

    deleted = fingerprint_store.delete(fp_id)
    if deleted:
        log_entry = state.add_log(
            event_type="FINGERPRINT_DELETED",
            message=f"Fingerprint deleted: {target['name']} (ID: {fp_id})",
            source="Admin Portal",
            status="warning"
        )
        await state.broadcast_to_clients({
            "type": "fingerprint_list_updated",
            "fingerprints": fingerprint_store.get_all(),
            "log": log_entry
        })
        return {"status": "success", "message": f"Profile '{target['name']}' deleted."}
    raise HTTPException(status_code=500, detail="Could not delete fingerprint profile.")

class LaptopBiometricVerifyRequest(BaseModel):
    user_name: Optional[str] = "Laptop User"
    auth_token: Optional[str] = None
    credential_id: Optional[str] = None

# --------------------------------------------------------------------------
# 3. Fingerprint Verification API (PERSISTENT UNLOCK: Stays unlocked until locked)
# --------------------------------------------------------------------------
@router.post("/fingerprint/verify-laptop")
async def verify_laptop_biometric(req: LaptopBiometricVerifyRequest):
    """
    Endpoint triggered specifically when Windows Hello / Touch ID / WebAuthn
    biometric scan succeeds on the laptop sensor!
    Checks if there are registered biometric users.
    """
    if state.gas_alert or state.gas_level >= state.gas_threshold:
        raise HTTPException(
            status_code=403,
            detail=f"EMERGENCY LOCKDOWN: Gas leakage detected ({state.gas_level} >= {state.gas_threshold} ADC)! Gas valve cannot be opened until air is safe."
        )

    all_users = fingerprint_store.get_all()
    if not all_users:
        raise HTTPException(
            status_code=403,
            detail="No fingerprints enrolled in database! Please enroll your fingerprint first in '+ Enroll New'."
        )

    # Match user by credential_id if provided, else check if user registered
    matched_user = None
    if req.credential_id:
        matched_user = fingerprint_store.find_by_credential_id(req.credential_id)

    if not matched_user:
        # If credential_id not tied to specific ID, use the authorized enrolled profile
        # (e.g. latest enrolled user or admin)
        matched_user = list(all_users.values())[0]

    user_name = matched_user.get("name", req.user_name or "Authorized User")
    role = matched_user.get("role", "Authorized")
    finger = matched_user.get("finger", "Laptop Biometric")

    log_entry = state.add_log(
        event_type="LAPTOP_FINGERPRINT_VERIFIED",
        message=f"Laptop Biometric Verified for {user_name} [{finger}] ({role}) - Gas Valve Unlocked & Servo Rotated",
        source="Laptop Biometric Sensor",
        status="success"
    )

    # Rotate ESP32 Servo to 90 degrees (Unlocks Gas Valve / Door)
    esp_call_result = await discovery_manager.call_esp32(
        "/unlock",
        method="GET",
        params={"source": f"Laptop Biometric: {user_name}"}
    )

    await state.send_to_esp32({
        "command": "unlock",
        "source": f"Laptop Biometric: {user_name}"
    })

    # Set persistent UNLOCKED state
    state.servo_state = "UNLOCKED"
    state.servo_angle = 90

    await state.broadcast_to_clients({
        "type": "fingerprint_result",
        "status": "success",
        "user": user_name,
        "role": role,
        "finger": finger,
        "esp32_called": esp_call_result.get("success", False),
        "esp32_url": esp_call_result.get("url"),
        "log": log_entry,
    })

    await state.broadcast_to_clients({
        "type": "lock_status",
        "state": "UNLOCKED",
        "angle": 90,
        "source": f"Laptop Biometric: {user_name}",
    })

    return {
        "status": "success",
        "message": f"Laptop fingerprint verified! Access granted to {user_name}. Gas valve servo UNLOCKED (90°).",
        "user": user_name,
        "role": role,
        "finger": finger,
        "door_unlocked": True,
        "esp32_response": esp_call_result
    }

@router.post("/fingerprint/verify")
async def verify_fingerprint(req: FingerprintVerifyRequest):
    if state.gas_alert or state.gas_level >= state.gas_threshold:
        raise HTTPException(
            status_code=403,
            detail=f"EMERGENCY LOCKDOWN: Gas leakage detected ({state.gas_level} >= {state.gas_threshold} ADC)! Gas valve cannot be opened until air is safe."
        )

    fp_id = req.fingerprint_id.strip()
    user_info = fingerprint_store.find_by_id(fp_id)

    # STRICT: only accept valid fingerprint profiles
    # Check that ID starts with 'fp_' AND exists in fingerprint_store AND is not an invalid/intruder id
    if user_info and fp_id.startswith("fp_") and not any(k in fp_id.lower() for k in ["invalid", "intruder", "unauthorized", "fake", "unknown"]):
        user_name = user_info.get("name", "Authorized User")
        role = user_info.get("role", "Member")
        finger = user_info.get("finger", "Biometric")

        log_entry = state.add_log(
            event_type="FINGERPRINT_VERIFIED",
            message=f"Fingerprint verified for {user_name} [{finger}] ({role}) - Door Unlocked",
            source="Biometric Scanner",
            status="success"
        )

        # Call ESP32 /unlock route (stays unlocked until locked)
        esp_call_result = await discovery_manager.call_esp32(
            "/unlock",
            method="GET",
            params={"source": f"Fingerprint: {user_name}"}
        )

        await state.send_to_esp32({
            "command": "unlock",
            "source": f"Fingerprint: {user_name}"
        })

        # Set persistent UNLOCKED state
        state.servo_state = "UNLOCKED"
        state.servo_angle = 90

        await state.broadcast_to_clients({
            "type": "fingerprint_result",
            "status": "success",
            "user": user_name,
            "role": role,
            "finger": finger,
            "esp32_called": esp_call_result.get("success", False),
            "esp32_url": esp_call_result.get("url"),
            "log": log_entry,
        })

        await state.broadcast_to_clients({
            "type": "lock_status",
            "state": "UNLOCKED",
            "angle": 90,
            "source": f"Fingerprint: {user_name}",
        })

        # NOTE: Auto-relock timer is completely removed! Stays unlocked until locked!

        return {
            "status": "success",
            "message": f"Fingerprint verified! Access granted to {user_name}. Door is UNLOCKED.",
            "user": user_name,
            "role": role,
            "finger": finger,
            "door_unlocked": True,
            "esp32_response": esp_call_result
        }
    else:
        log_entry = state.add_log(
            event_type="FINGERPRINT_REJECTED",
            message=f"Unrecognized fingerprint scan (ID: {fp_id})",
            source="Biometric Scanner",
            status="error"
        )

        await state.broadcast_to_clients({
            "type": "fingerprint_result",
            "status": "denied",
            "message": "Fingerprint not recognized. Access denied.",
            "log": log_entry
        })

        raise HTTPException(status_code=403, detail="Fingerprint access denied: Not registered in system.")

# --------------------------------------------------------------------------
# 4. Direct Servo Control API (PERSISTENT: No auto-relock)
# --------------------------------------------------------------------------
@router.post("/servo/unlock")
async def unlock_servo(req: ServoControlRequest = ServoControlRequest()):
    """Unlocks the door (rotates to 90°) and KEEPS IT UNLOCKED until locked."""
    if state.gas_alert or state.gas_level >= state.gas_threshold:
        raise HTTPException(
            status_code=403,
            detail=f"EMERGENCY LOCKDOWN: Gas leakage detected ({state.gas_level} >= {state.gas_threshold} ADC)! Gas valve cannot be opened until air is safe."
        )

    state.servo_state = "UNLOCKED"
    state.servo_angle = 90

    log_entry = state.add_log(
        event_type="REMOTE_UNLOCK",
        message=f"Door unlocked via {req.source} (Keeps open until Lock clicked)",
        source=req.source,
        status="success"
    )

    esp_res = await discovery_manager.call_esp32("/unlock", params={"source": req.source})
    await state.send_to_esp32({"command": "unlock", "source": req.source})

    await state.broadcast_to_clients({
        "type": "lock_status",
        "state": "UNLOCKED",
        "angle": 90,
        "source": req.source,
        "log": log_entry
    })

    return {
        "status": "success", 
        "state": "UNLOCKED", 
        "angle": 90, 
        "message": "Door unlocked. Stays open until you click Lock.",
        "esp32_call": esp_res
    }

@router.post("/servo/lock")
async def lock_servo(source: str = "Web Dashboard"):
    """Locks the door (rotates to 0°)."""
    state.servo_state = "LOCKED"
    state.servo_angle = 0

    log_entry = state.add_log(
        event_type="REMOTE_LOCK",
        message=f"Door locked via {source}",
        source=source,
        status="warning"
    )

    esp_res = await discovery_manager.call_esp32("/lock", params={"source": source})
    await state.send_to_esp32({"command": "lock", "source": source})

    await state.broadcast_to_clients({
        "type": "lock_status",
        "state": "LOCKED",
        "angle": 0,
        "source": source,
        "log": log_entry
    })

    return {
        "status": "success", 
        "state": "LOCKED", 
        "angle": 0, 
        "message": "Door locked successfully.",
        "esp32_call": esp_res
    }

# --------------------------------------------------------------------------
# 5. MQ-2 Gas & Buzzer Endpoints
# --------------------------------------------------------------------------
@router.get("/gas/status")
async def get_gas_status():
    """Retrieve current MQ-2 gas sensor readings & alarm state."""
    return {
        "gas_level": state.gas_level,
        "gas_alert": state.gas_alert,
        "gas_threshold": state.gas_threshold,
        "buzzer_active": state.buzzer_active,
        "buzzer_muted": state.buzzer_muted
    }

@router.post("/buzzer/test")
async def test_buzzer():
    """Triggers a 350ms test chirp on the ESP32 buzzer."""
    esp_res = await discovery_manager.call_esp32("/buzzer/test")
    state.add_log("BUZZER_TEST", "Buzzer test triggered", source="Dashboard", status="info")
    return {"status": "success", "message": "Buzzer test triggered", "esp32_call": esp_res}

@router.post("/buzzer/mute")
async def toggle_buzzer_mute():
    """Toggles buzzer mute on ESP32."""
    esp_res = await discovery_manager.call_esp32("/buzzer/mute")
    state.buzzer_muted = not state.buzzer_muted
    msg = "Buzzer muted" if state.buzzer_muted else "Buzzer unmuted"
    log_entry = state.add_log("BUZZER_MUTE", msg, source="Dashboard", status="warning")
    await state.broadcast_to_clients({
        "type": "buzzer_mute_changed",
        "buzzer_muted": state.buzzer_muted,
        "log": log_entry
    })
    return {"status": "success", "buzzer_muted": state.buzzer_muted, "esp32_call": esp_res}

# --------------------------------------------------------------------------
# 6. Master PIN Update API
# --------------------------------------------------------------------------
@router.post("/pin/update")
async def update_pin(req: PinUpdateRequest):
    old_pin = state.current_pin
    state.current_pin = req.new_pin

    log_entry = state.add_log(
        event_type="PIN_CHANGED",
        message=f"Master PIN changed from '{old_pin}' to '{req.new_pin}'",
        source="Admin Dashboard",
        status="warning"
    )

    esp_res = await discovery_manager.call_esp32("/set_pin", params={"pin": req.new_pin})
    await state.send_to_esp32({"command": "set_pin", "pin": req.new_pin})

    await state.broadcast_to_clients({
        "type": "pin_updated",
        "new_pin": req.new_pin,
        "esp32_call": esp_res,
        "log": log_entry
    })

    return {"status": "success", "new_pin": req.new_pin, "esp32_call": esp_res}

# --------------------------------------------------------------------------
# 7. Keypad Simulation API (PERSISTENT UNLOCK: Stays unlocked until locked)
# --------------------------------------------------------------------------
@router.post("/keypad/press")
async def simulate_keypad_press(req: KeypadSimulateRequest):
    key = req.key.upper()

    if key == "#":
        if state.servo_state == "UNLOCKED":
            # If door is already unlocked, pressing '#' locks it!
            state.servo_state = "LOCKED"
            state.servo_angle = 0
            await discovery_manager.call_esp32("/lock", params={"source": "Web Keypad (# Lock)"})
            log_entry = state.add_log("KEYPAD_LOCK", "Door locked via Keypad '#' button", source="Web Keypad", status="warning")
            await state.broadcast_to_clients({
                "type": "lock_status",
                "state": "LOCKED",
                "angle": 0,
                "source": "Web Keypad",
                "log": log_entry
            })
            state.pin_buffer = ""
            return {"status": "success", "action": "locked", "state": "LOCKED"}

        # Door is locked: check PIN
        is_correct = (state.pin_buffer == state.current_pin)
        status_label = "success" if is_correct else "error"
        msg = "Correct PIN entered - Door Unlocked" if is_correct else f"Invalid PIN entered ({state.pin_buffer})"

        log_entry = state.add_log("KEYPAD_SUBMIT", msg, source="Web Keypad", status=status_label)

        if is_correct:
            state.servo_state = "UNLOCKED"
            state.servo_angle = 90
            await discovery_manager.call_esp32("/unlock", params={"source": "Web Keypad"})

        state.pin_buffer = ""

        await state.broadcast_to_clients({
            "type": "pin_result",
            "status": status_label,
            "message": msg,
            "is_correct": is_correct,
            "log": log_entry
        })

        if is_correct:
            await state.broadcast_to_clients({
                "type": "lock_status",
                "state": "UNLOCKED",
                "angle": 90,
                "source": "Keypad PIN"
            })

    elif key == "*":
        if state.servo_state == "UNLOCKED":
            # '*' also locks if unlocked
            state.servo_state = "LOCKED"
            state.servo_angle = 0
            await discovery_manager.call_esp32("/lock", params={"source": "Web Keypad (* Lock)"})
            await state.broadcast_to_clients({
                "type": "lock_status",
                "state": "LOCKED",
                "angle": 0,
                "source": "Web Keypad"
            })
        state.pin_buffer = ""
        log_entry = state.add_log("KEYPAD_CLEAR", "PIN buffer cleared", source="Web Keypad", status="info")
        await state.broadcast_to_clients({
            "type": "pin_clear",
            "message": "PIN cleared",
            "log": log_entry
        })

    elif key == "D":
        # 'D' toggle key
        new_state = "LOCKED" if state.servo_state == "UNLOCKED" else "UNLOCKED"
        state.servo_state = new_state
        state.servo_angle = 90 if new_state == "UNLOCKED" else 0
        route = "/unlock" if new_state == "UNLOCKED" else "/lock"
        await discovery_manager.call_esp32(route, params={"source": "Keypad (D Key)"})
        log_entry = state.add_log("KEYPAD_TOGGLE", f"Door toggled to {new_state}", source="Web Keypad (D)", status="info")
        await state.broadcast_to_clients({
            "type": "lock_status",
            "state": new_state,
            "angle": state.servo_angle,
            "source": "Keypad (D Key)",
            "log": log_entry
        })
    else:
        if len(state.pin_buffer) < 8:
            state.pin_buffer += key
        state.last_key = key
        state.last_key_time = datetime.now().strftime("%H:%M:%S")

        await state.broadcast_to_clients({
            "type": "key_press",
            "key": key,
            "entered_length": len(state.pin_buffer),
            "masked_pin": "●" * len(state.pin_buffer),
            "source": "Web Keypad"
        })

    return {
        "status": "success",
        "key_processed": key,
        "pin_buffer_length": len(state.pin_buffer)
    }

# --------------------------------------------------------------------------
# 8. System Status & Logs
# --------------------------------------------------------------------------
@router.get("/status")
async def get_system_status():
    snap = state.get_snapshot()
    snap["env_esp32_ip"] = get_esp32_ip_from_env()
    snap["fingerprints"] = fingerprint_store.get_all()
    return snap

# --------------------------------------------------------------------------
# 9. Gas Cylinder Weight (Simulated) Endpoints
# --------------------------------------------------------------------------
class StoveToggleRequest(BaseModel):
    source: str = "Dashboard"

@router.get("/gas/weight")
async def get_gas_weight():
    """Return current simulated LPG cylinder weight, fill percentage, days left, and history."""
    return {
        "gas_weight": round(state.gas_weight, 3),
        "gas_weight_full": state.gas_weight_full,
        "gas_percent": state.get_gas_percent(),
        "days_left": state.get_estimated_days_left(),
        "stove_active": state.stove_active,
        "weight_leak_alert": state.weight_leak_alert,
        "history": state.gas_weight_history
    }

@router.post("/stove/toggle")
async def toggle_stove(req: StoveToggleRequest = StoveToggleRequest()):
    """Toggle the simulated cooking stove on/off (affects weight consumption rate)."""
    state.stove_active = not state.stove_active
    status = "ON" if state.stove_active else "OFF"
    log_entry = state.add_log(
        "STOVE_TOGGLED",
        f"Simulated stove turned {status}",
        source=req.source,
        status="info"
    )
    await state.broadcast_to_clients({
        "type": "weight_update",
        "gas_weight": round(state.gas_weight, 3),
        "gas_percent": state.get_gas_percent(),
        "days_left": state.get_estimated_days_left(),
        "stove_active": state.stove_active,
        "weight_leak_alert": state.weight_leak_alert,
        "history": state.gas_weight_history,
        "log": log_entry
    })
    return {"status": "success", "stove_active": state.stove_active, "stove_status": status}

@router.post("/gas/refill")
async def refill_cylinder():
    """Simulate a cylinder refill — resets weight to full (15.3 kg)."""
    from datetime import datetime
    state.gas_weight = state.gas_weight_full
    state.weight_leak_alert = False
    # Append a refill entry to history
    today = datetime.now().strftime("%b %d")
    state.gas_weight_history.append({
        "date": today,
        "weight": state.gas_weight_full,
        "percent": 100.0
    })
    # Keep last 30 days only
    state.gas_weight_history = state.gas_weight_history[-30:]
    log_entry = state.add_log(
        "CYLINDER_REFILLED",
        f"Cylinder refilled to full ({state.gas_weight_full} kg)",
        source="Dashboard",
        status="success"
    )
    await state.broadcast_to_clients({
        "type": "weight_update",
        "gas_weight": state.gas_weight,
        "gas_percent": 100.0,
        "days_left": state.get_estimated_days_left(),
        "stove_active": state.stove_active,
        "weight_leak_alert": False,
        "history": state.gas_weight_history,
        "log": log_entry
    })
    return {"status": "success", "message": "Cylinder refilled to full.", "gas_weight": state.gas_weight}

@router.post("/gas/leak_test")
async def simulate_leak():
    """Force a rapid weight drop to simulate a gas leak (for testing leak detection)."""
    drop = 1.2
    state.gas_weight = max(0.0, state.gas_weight - drop)
    state.weight_leak_alert = True
    log_entry = state.add_log(
        "LEAK_SIMULATED",
        f"Simulated gas leak! Weight dropped by {drop} kg → {state.gas_weight:.2f} kg",
        source="Leak Test",
        status="error"
    )
    await state.broadcast_to_clients({
        "type": "weight_update",
        "gas_weight": round(state.gas_weight, 3),
        "gas_percent": state.get_gas_percent(),
        "days_left": state.get_estimated_days_left(),
        "stove_active": state.stove_active,
        "weight_leak_alert": True,
        "history": state.gas_weight_history,
        "log": log_entry
    })
    return {"status": "leak_simulated", "gas_weight": round(state.gas_weight, 3), "alert": True}

@router.post("/gas/consume")
async def simulate_consumption(hours: float = 1.0):
    """Manually simulate N hours of stove usage to decrease gas weight."""
    consumed = round(state.burn_rate_kg_hr * hours, 3)
    state.gas_weight = max(0.0, state.gas_weight - consumed)
    log_entry = state.add_log(
        "GAS_CONSUMED",
        f"Simulated {hours}h burn → -{consumed} kg | Remaining: {state.gas_weight:.2f} kg",
        source="Dashboard",
        status="info"
    )
    await state.broadcast_to_clients({
        "type": "weight_update",
        "gas_weight": round(state.gas_weight, 3),
        "gas_percent": state.get_gas_percent(),
        "days_left": state.get_estimated_days_left(),
        "stove_active": state.stove_active,
        "weight_leak_alert": state.weight_leak_alert,
        "history": state.gas_weight_history,
        "log": log_entry
    })
    return {"status": "success", "consumed_kg": consumed, "gas_weight": round(state.gas_weight, 3)}

@router.delete("/logs")
async def clear_logs():
    state.logs.clear()
    state.add_log("LOGS_CLEARED", "Activity log cleared by user", source="Admin", status="info")
    await state.broadcast_to_clients({"type": "logs_cleared", "recent_logs": state.logs})
    return {"status": "success", "message": "Logs cleared"}

# --------------------------------------------------------------------------
# 10. Export Alerts & Logs to CSV (Excel-Compatible)
# --------------------------------------------------------------------------
@router.get("/logs/export-csv")
async def export_logs_csv(alerts_only: bool = False):
    """
    Export system activity logs & alerts to a downloadable CSV file.
    Compatible with Microsoft Excel, Google Sheets, LibreOffice Calc.
    """
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\r\n")

    # CSV Header Row
    writer.writerow([
        "Log ID",
        "Date",
        "Time",
        "Full Timestamp",
        "Event Type",
        "Severity / Status",
        "Source",
        "Message / Details",
        "Gas Cylinder Weight (kg)",
        "Gas Sensor Level (ADC)",
        "Gas Valve / Servo State"
    ])

    logs_to_export = state.logs
    if alerts_only:
        logs_to_export = [
            l for l in logs_to_export 
            if l.get("status") in ("warning", "error") or "ALERT" in l.get("type", "") or "LEAK" in l.get("type", "")
        ]

    for log in logs_to_export:
        writer.writerow([
            log.get("id", ""),
            log.get("date", datetime.now().strftime("%Y-%m-%d")),
            log.get("timestamp", ""),
            log.get("datetime", f"{log.get('date', datetime.now().strftime('%Y-%m-%d'))} {log.get('timestamp', '')}"),
            log.get("type", "EVENT"),
            log.get("status", "info").upper(),
            log.get("source", "System"),
            log.get("message", ""),
            log.get("gas_weight", round(state.gas_weight, 2)),
            log.get("gas_level", state.gas_level),
            log.get("servo_state", state.servo_state)
        ])

    csv_data = output.getvalue()
    output.close()

    # Prepend UTF-8 BOM so Microsoft Excel renders accented characters properly
    excel_ready_csv = "\ufeff" + csv_data
    filename = f"gas_alerts_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return Response(
        content=excel_ready_csv,
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
            "Access-Control-Expose-Headers": "Content-Disposition"
        }
    )
