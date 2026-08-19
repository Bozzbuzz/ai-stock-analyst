@echo off
title AI Stock Analyst - Local Server
echo ====================================================
echo Starting AI Stock Analyst Local Server...
echo ====================================================
echo.

:: Check if virtual environment exists
if not exist "venv" (
    echo [WARNING] Virtual environment 'venv' not found.
    echo Creating virtual environment...
    python -m venv venv
)

echo Installing/Updating dependencies...
venv\Scripts\python.exe -m pip install -r requirements.txt

echo.
echo ====================================================
echo   AKSES DARI KOMPUTER INI:
echo   http://127.0.0.1:5000/
echo.
echo   AKSES DARI IPAD / HP (WiFi yang sama):
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    for /f "tokens=1" %%b in ("%%a") do echo   http://%%b:5000/
)
echo.
echo   Tekan Ctrl+C untuk menghentikan server.
echo ====================================================
echo.
venv\Scripts\python.exe web_app.py

pause
