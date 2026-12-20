import json
from datetime import datetime
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.state import state

router = APIRouter(tags=["WebSockets"])

# --------------------------------------------------------------------------
# WebSocket Endpoint for ESP32 Microcontroller
# --------------------------------------------------------------------------
@router.websocket("/ws/esp32")
async def esp32_websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    
    client_ip = websocket.client.host if websocket.client else "Unknown IP"
    state.esp32_connections.add(websocket)
    state.esp32_connected = True
    state.esp32_ip = client_ip
    state.last_seen = datetime.now().strftime("%H:%M:%S")
    
    log_entry = state.add_log(
        event_type="ESP32_CONNECTED",
        message=f"ESP32 hardware connected from {client_ip}",
        source="Hardware",
        status="success"
    )
    
    # Notify all web browser dashboards
    await state.broadcast_to_clients({
        "type": "esp32_status",
        "connected": True,
        "ip": client_ip,
        "last_seen": state.last_seen,
        "log": log_entry
    })
    
    try:
        while True:
            raw_text = await websocket.receive_text()
            state.last_seen = datetime.now().strftime("%H:%M:%S")
            
            try:
                data = json.loads(raw_text)
            except Exception:
                continue
                
            event = data.get("event")
            
            # 1. LIVE KEYPAD STREAMING (User pressed a key)
            if event == "key_press":
                key = str(data.get("key", ""))
                length = data.get("entered_length", 0)
                state.last_key = key
                state.last_key_time = datetime.now().strftime("%H:%M:%S")
                
                # Keep server-side pin_buffer in sync
                pin_val = data.get("entered_pin")
                if pin_val is not None:
                    state.pin_buffer = str(pin_val)
                elif key.isdigit():
                    if len(state.pin_buffer) < 4:
                        state.pin_buffer += key
                        
                log_entry = state.add_log(
                    event_type="KEYPAD_KEY",
                    message=f"Keypad button '{key}' pressed",
                    source="ESP32 Keypad",
                    status="info"
                )
                
                # Stream immediately to all connected browsers
                await state.broadcast_to_clients({
                    "type": "key_press",
                    "key": key,
                    "entered_length": length,
                    "entered_pin": state.pin_buffer,
                    "masked_pin": "●" * len(state.pin_buffer),
                    "source": "ESP32 Keypad",
                    "log": log_entry
                })
                
            # 2. KEYPAD SUBMISSION RESULT (PIN check)
            elif event == "pin_result":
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
                
            # 3. KEYPAD CLEAR BUTTON (*)
            elif event == "pin_clear":
                state.pin_buffer = ""
                log_entry = state.add_log(
                    event_type="PIN_CLEARED",
                    message="Keypad PIN buffer cleared",
                    source="ESP32 Keypad",
                    status="info"
                )
                
                await state.broadcast_to_clients({
                    "type": "pin_clear",
                    "message": "PIN buffer cleared",
                    "log": log_entry
                })
                
            # 4. SERVO LOCK / UNLOCK STATUS CHANGE
            elif event == "lock_status":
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
                
            # 5. ESP32 READY / BOOT ANNOUNCEMENT
            elif event == "esp32_ready":
                cur_state = data.get("state", "LOCKED")
                state.servo_state = cur_state
                if "current_pin" in data:
                    state.current_pin = data["current_pin"]
                    
                log_entry = state.add_log(
                    event_type="ESP32_READY",
                    message="ESP32 ready & synchronized",
                    source="Hardware",
                    status="success"
                )
                
                await state.broadcast_to_clients({
                    "type": "esp32_ready",
                    "state": cur_state,
                    "current_pin": state.current_pin,
                    "log": log_entry
                })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[ESP32 WS Error] {e}")
    finally:
        state.esp32_connections.discard(websocket)
        state.esp32_connected = len(state.esp32_connections) > 0
        
        log_entry = state.add_log(
            event_type="ESP32_DISCONNECTED",
            message="ESP32 hardware disconnected",
            source="Hardware",
            status="warning"
        )
        
        await state.broadcast_to_clients({
            "type": "esp32_status",
            "connected": state.esp32_connected,
            "ip": state.esp32_ip,
            "log": log_entry
        })


# --------------------------------------------------------------------------
# WebSocket Endpoint for Web Browser Dashboards
# --------------------------------------------------------------------------
@router.websocket("/ws/client")
async def client_websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    state.client_connections.add(websocket)
    
    # Send complete state snapshot immediately upon connection
    snapshot = state.get_snapshot()
    await websocket.send_text(json.dumps(snapshot))
    
    try:
        while True:
            text = await websocket.receive_text()
            try:
                msg = json.loads(text)
                # Handle client-side ping/commands
                if msg.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong", "time": datetime.now().strftime("%H:%M:%S")}))
            except Exception:
                pass
    except WebSocketDisconnect:
        pass
    finally:
        state.client_connections.discard(websocket)

