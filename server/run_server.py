import uvicorn
import socket

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

if __name__ == "__main__":
    local_ip = get_local_ip()
    print("=" * 60)
    print("  ESP32 Smart Access & Biometric Live Hub Server")
    print("=" * 60)
    print(f"  * Web Dashboard:       http://localhost:8000")
    print(f"  * Local Network Access: http://{local_ip}:8000")
    print(f"  * ESP32 WebSocket URL: ws://{local_ip}:8000/ws/esp32")
    print(f"  * Interactive API Docs: http://localhost:8000/docs")
    print("=" * 60)
    print(f"  [!] IMPORTANT: Put '{local_ip}' into esp32/esp32_smart_lock/config.h")
    print("=" * 60)
    
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

