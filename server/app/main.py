import asyncio
import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.routers import api, ws
from app.state import state
from app.discovery import discovery_manager, gas_weight_simulation_loop

app = FastAPI(
    title="ESP32 Smart Lock & Biometric API",
    description="Live Dashboard & API for ESP32 Matrix Keypad, Servo Motor, and Biometric Fingerprint System",
    version="2.1.0"
)

# Enable CORS for flexible integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(api.router)
app.include_router(ws.router)

# Mount Static Files (Frontend UI)
static_dir = os.path.join(os.path.dirname(__file__), "..", "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
async def root():
    index_file = os.path.join(static_dir, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "ESP32 Smart Lock API is running. Visit /docs for Swagger API documentation."}

@app.on_event("startup")
async def on_startup():
    # Start auto-discovery for ESP32 on the network
    discovery_manager.start()
    # Start the simulated gas weight consumption background loop
    asyncio.create_task(gas_weight_simulation_loop())
    state.add_log("SERVER_START", "FastAPI server, ESP32 Auto-Discovery & Gas Weight Monitor started", source="Server", status="success")
