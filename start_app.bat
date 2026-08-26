@echo off
TITLE AI-STOCK-ANALYST Cloud VPS Server Startup
CLS

echo =========================================================================
echo               AI-STOCK-ANALYST - CLOUD VPS STARTUP SCRIPT
echo =========================================================================
echo.

:: 1. Cek Virtual Environment
IF EXIST "venv\Scripts\activate.bat" (
    echo [OK] Mengaktifkan Python Virtual Environment (venv)...
    call venv\Scripts\activate.bat
) ELSE (
    echo [WARNING] venv tidak ditemukan, menggunakan Python bawaan sistem...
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

set /p mode="Masukkan pilihan [1-3] (Default: 1): "
IF "%mode%"=="" set mode=1

echo.
IF "%mode%"=="1" (
    echo [INFO] Memulai Mode Public Cloud Tunnel...
    echo.
    WHERE cloudflared >nul 2>nul
    IF %ERRORLEVEL% EQU 0 (
        echo [OK] Cloudflare Tunnel ditemukan! Membuka Public HTTPS Tunnel...
        echo -------------------------------------------------------------------------
        start "Cloudflare Tunnel" cmd /k "cloudflared tunnel --url http://localhost:5000"
        echo [SUCCESS] Cloudflare Tunnel telah dibuka di jendela terpisah.
        echo [INFO] Tautan Public HTTPS akan muncul di jendela Cloudflare Tunnel!
        echo -------------------------------------------------------------------------
    ) ELSE (
        WHERE ngrok >nul 2>nul
        IF %ERRORLEVEL% EQU 0 (
            echo [OK] Ngrok ditemukan! Membuka Public Tunnel...
            start "Ngrok Tunnel" cmd /k "ngrok http 5000"
            echo [SUCCESS] Ngrok Tunnel dibuka di jendela terpisah.
        ) ELSE (
            echo [NOTICE] cloudflared / ngrok belum terinstall pada sistem.
            echo.
            echo Untuk menginstall Cloudflare Tunnel gratis (1x klik):
            echo   winget install Cloudflare.cloudflared
            echo.
            echo Atau Ngrok:
            echo   winget install ngrok.ngrok
            echo.
            echo Server tetap berjalan dalam Mode LAN...
        )
    )
    set HOST=0.0.0.0
) ELSE IF "%mode%"=="2" (
    echo [INFO] Memulai Mode LAN Wi-Fi Lokal...
    set HOST=0.0.0.0
) ELSE (
    echo [INFO] Memulai Mode Localhost Only...
    set HOST=127.0.0.1
)

set PORT=5000
echo.
echo =========================================================================
echo   MEMULAI SERVER FLASK (http://%HOST%:%PORT%)...
echo   Tekan CTRL+C di jendela ini untuk menghentikan server.
echo =========================================================================
echo.

python web_app.py
pause
