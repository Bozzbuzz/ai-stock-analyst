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
echo Running web_app.py at http://127.0.0.1:5000/
echo Press Ctrl+C in this window to stop the server.
echo ====================================================
venv\Scripts\python.exe web_app.py

pause
