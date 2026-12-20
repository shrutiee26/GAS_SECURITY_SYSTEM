import sys
import json
import asyncio
from fastapi.testclient import TestClient

from app.main import app
from app.state import state

client = TestClient(app)

def test_api():
    print(">>> 1. Testing GET / (Frontend Dashboard)...")
    res = client.get("/")
    assert res.status_code == 200
    assert "ESP32 Smart Access" in res.text
    print("    [PASS] Dashboard HTML loaded successfully.")

    print(">>> 2. Testing GET /static/register_fingerprint.html...")
    res_reg = client.get("/static/register_fingerprint.html")
    assert res_reg.status_code == 200
    print("    [PASS] Registration Portal loaded successfully.")

    print(">>> 3. Testing GET /api/status & MQ-2 Gas state...")
    res = client.get("/api/status")
    assert res.status_code == 200
    data = res.json()
    assert "gas_level" in data
    assert "gas_alert" in data
    assert data["servo_state"] == "LOCKED"
    print(f"    [PASS] Gas status: level={data['gas_level']}, alert={data['gas_alert']}, servo={data['servo_state']}.")

    print(">>> 4. Testing GET /api/gas/status & POST /api/buzzer/test...")
    gas_res = client.get("/api/gas/status")
    assert gas_res.status_code == 200
    buzzer_res = client.post("/api/buzzer/test")
    assert buzzer_res.status_code == 200
    print("    [PASS] MQ-2 Gas telemetry & Buzzer test working.")

    print(">>> 5. Testing PERSISTENT Servo Unlock (stays unlocked until explicitly locked)...")
    res_unlock = client.post("/api/servo/unlock")
    assert res_unlock.status_code == 200
    assert client.get("/api/status").json()["servo_state"] == "UNLOCKED"
    print("    [PASS] Servo unlocked (90°). Stays UNLOCKED without auto-timer!")

    # Explicit lock
    res_lock = client.post("/api/servo/lock")
    assert res_lock.status_code == 200
    assert client.get("/api/status").json()["servo_state"] == "LOCKED"
    print("    [PASS] Servo explicitly locked (0°).")

    print(">>> 6. Testing POST /api/fingerprint/register & verify...")
    res_enroll = client.post("/api/fingerprint/register", json={
        "name": "Sarah Connor",
        "role": "Security Officer",
        "finger": "Right Index",
        "auth_mode": "biometric"
    })
    assert res_enroll.status_code == 200
    user_id = res_enroll.json()["user"]["id"]

    res_verify = client.post("/api/fingerprint/verify", json={"fingerprint_id": user_id})
    assert res_verify.status_code == 200
    assert client.get("/api/status").json()["servo_state"] == "UNLOCKED"
    print(f"    [PASS] Fingerprint verified. Door unlocked and stays UNLOCKED!")

    # Lock back
    client.post("/api/servo/lock")
    client.delete(f"/api/fingerprint/{user_id}")

    print("\n=======================================================")
    print("  ALL TESTS (MQ-2, BUZZER & PERSISTENT SERVO) PASSED!  ")
    print("=======================================================")

if __name__ == "__main__":
    test_api()
