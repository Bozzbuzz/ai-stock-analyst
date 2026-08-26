@echo off
:: Moving to script directory
cd /d "%~dp0"

TITLE AI-STOCK-ANALYST Cloud VPS Server Startup
CLS

echo =========================================================================
echo               AI-STOCK-ANALYST - CLOUD VPS STARTUP SCRIPT
echo =========================================================================
echo.

:: Check Python executable (Virtualenv vs System)
IF EXIST "venv\Scripts\python.exe" (
    echo [OK] Virtual Environment ditemukan: venv\Scripts\python.exe
    set "PYTHON_CMD=venv\Scripts\python.exe"
) ELSE (
    echo [WARNING] venv tidak ditemukan, mencoba Python bawaan sistem...
    set "PYTHON_CMD=python"
)

echo.
echo -------------------------------------------------------------------------
echo PILIH MODE AKSES SERVER:
echo -------------------------------------------------------------------------
echo [1] PUBLIC CLOUD TUNNEL (Recommended: Akses dari mana saja di Internet)
echo     Membuka HTTPS Public Tunnel via Cloudflare / Ngrok (Seolah Cloud VPS)
echo [2] LAN / WI-FI LOKAL (Akses dari HP / perangkat di Wi-Fi yang sama)
echo [3] LOCALHOST ONLY (Akses hanya dari laptop ini 127.0.0.1)
echo -------------------------------------------------------------------------
echo.

set "mode=1"
set /p mode="Masukkan pilihan [1-3] (Default: 1): "

IF "%mode%"=="1" GOTO MODE_TUNNEL
IF "%mode%"=="2" GOTO MODE_LAN
IF "%mode%"=="3" GOTO MODE_LOCAL

:MODE_TUNNEL
echo.
echo [INFO] Memulai Mode Public Cloud Tunnel...
echo.
WHERE cloudflared >nul 2>nul
IF %ERRORLEVEL% EQU 0 (
    echo [OK] Cloudflare Tunnel ditemukan! Membuka Public HTTPS Tunnel...
    echo -------------------------------------------------------------------------
    start "Cloudflare Public Tunnel" cmd /k "cloudflared tunnel --url http://localhost:5000"
    echo [SUCCESS] Cloudflare Tunnel telah dibuka di jendela terpisah.
    echo [INFO] Tautan Public HTTPS akan muncul di jendela Cloudflare Tunnel!
    echo -------------------------------------------------------------------------
    GOTO LAUNCH_SERVER
)

WHERE ngrok >nul 2>nul
IF %ERRORLEVEL% EQU 0 (
    echo [OK] Ngrok ditemukan! Membuka Public Tunnel...
    start "Ngrok Public Tunnel" cmd /k "ngrok http 5000"
    echo [SUCCESS] Ngrok Tunnel dibuka di jendela terpisah.
    GOTO LAUNCH_SERVER
)

echo [NOTICE] cloudflared / ngrok belum terinstall pada sistem.
echo.
echo Untuk menginstall Cloudflare Tunnel gratis (1x klik):
echo   winget install Cloudflare.cloudflared
echo.
echo Atau Ngrok:
echo   winget install ngrok.ngrok
echo.
echo Server tetap berjalan dalam Mode LAN...
GOTO MODE_LAN

:MODE_LAN
set "HOST=0.0.0.0"
GOTO LAUNCH_SERVER

:MODE_LOCAL
set "HOST=127.0.0.1"
GOTO LAUNCH_SERVER

:LAUNCH_SERVER
IF "%HOST%"=="" set "HOST=0.0.0.0"
set "PORT=5000"

echo.
echo =========================================================================
echo   MEMULAI SERVER FLASK (http://%HOST%:%PORT%)...
echo   Tekan CTRL+C di jendela ini untuk menghentikan server.
echo =========================================================================
echo.

%PYTHON_CMD% web_app.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Terjadi kesalahan saat menjalankan aplikasi (Code %ERRORLEVEL%).
    echo.
)

echo.
echo Server telah berhenti.
pause
