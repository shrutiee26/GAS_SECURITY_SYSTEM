@echo off
title ESP32 Smart Access Server
echo ========================================================
echo   Starting ESP32 Smart Lock ^& Biometric Web Server...
echo ========================================================

cd /d "%~dp0"

IF NOT EXIST "venv\Scripts\activate.bat" (
    echo [INFO] Virtual environment not found. Creating venv...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo [INFO] Installing requirements...
    pip install -r requirements.txt
) ELSE (
    call venv\Scripts\activate.bat
)

python run_server.py
pause

