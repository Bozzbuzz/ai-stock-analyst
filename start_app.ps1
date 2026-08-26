<#
.SYNOPSIS
    Startup script untuk menjalankan aplikasi AI-Stock-Analyst sebagai Cloud VPS / Remote Server.
#>

$Host.UI.RawUI.WindowTitle = "AI-Stock-Analyst Cloud VPS Server"
Clear-Host

Write-Host "=========================================================================" -ForegroundColor Cyan
Write-Host "           AI-STOCK-ANALYST - CLOUD VPS STARTUP SCRIPT                   " -ForegroundColor Yellow
Write-Host "=========================================================================" -ForegroundColor Cyan
Write-Host ""

# 1. Activate Virtual Environment
$VenvPath = ".\venv\Scripts\Activate.ps1"
if (Test-Path $VenvPath) {
    Write-Host "[OK] Mengaktifkan Python Virtual Environment (venv)..." -ForegroundColor Green
    & $VenvPath
} else {
    Write-Host "[WARNING] venv tidak ditemukan, menggunakan Python bawaan sistem..." -ForegroundColor Yellow
}

# 2. Get Local IPv4 Address
$LocalIP = (Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias "Wi-Fi","Ethernet","vEthernet*" -ErrorAction SilentlyContinue | 
            Where-Host {$_.IPAddress -notlike "169.254.*" -and $_.IPAddress -ne "127.0.0.1"} | 
            Select-Object -First 1 -ExpandProperty IPAddress)
if (-not $LocalIP) { $LocalIP = "localhost" }

Write-Host ""
Write-Host "-------------------------------------------------------------------------" -ForegroundColor DarkGray
Write-Host "PILIH MODE AKSES SERVER:" -ForegroundColor White
Write-Host "-------------------------------------------------------------------------" -ForegroundColor DarkGray
Write-Host " [1] PUBLIC CLOUD TUNNEL " -NoNewline -ForegroundColor Green
Write-Host "(Recommended: Akses dari mana saja di Internet via Cloudflare/Ngrok)"
Write-Host " [2] LAN / WI-FI LOKAL    " -NoNewline -ForegroundColor Cyan
Write-Host "(Akses dari HP / perangkat lain di Wi-Fi yang sama: http://$LocalIP`:5000)"
Write-Host " [3] LOCALHOST ONLY       " -NoNewline -ForegroundColor Gray
Write-Host "(Akses dari laptop ini saja: http://127.0.0.1:5000)"
Write-Host "-------------------------------------------------------------------------" -ForegroundColor DarkGray

$Choice = Read-Host "Masukkan pilihan [1-3] (Default: 1)"
if ([string]::IsNullOrWhiteSpace($Choice)) { $Choice = "1" }

$Env:PORT = "5000"

if ($Choice -eq "1") {
    $Env:HOST = "0.0.0.0"
    Write-Host "`n[INFO] Memeriksa ketersediaan Public Tunnel Tool..." -ForegroundColor Yellow
    
    $Cloudflared = Get-Command cloudflared -ErrorAction SilentlyContinue
    $Ngrok = Get-Command ngrok -ErrorAction SilentlyContinue

    if ($Cloudflared) {
        Write-Host "[OK] Cloudflare Tunnel ditemukan! Membuka Public HTTPS Tunnel..." -ForegroundColor Green
        Start-Process cmd -ArgumentList "/k title Cloudflare Public Tunnel && cloudflared tunnel --url http://localhost:5000"
        Write-Host "[SUCCESS] Cloudflare Tunnel berjalan di jendela terpisah." -ForegroundColor Green
        Write-Host "[IMPORTANT] Salin URL HTTPS (misal: https://xxx.trycloudflare.com) yang muncul di jendela Cloudflare!" -ForegroundColor Magenta
    } elseif ($Ngrok) {
        Write-Host "[OK] Ngrok ditemukan! Membuka Public Tunnel..." -ForegroundColor Green
        Start-Process cmd -ArgumentList "/k title Ngrok Public Tunnel && ngrok http 5000"
        Write-Host "[SUCCESS] Ngrok Tunnel berjalan di jendela terpisah." -ForegroundColor Green
    } else {
        Write-Host "[NOTICE] cloudflared / ngrok belum terinstall." -ForegroundColor Red
        Write-Host "Instalasi cepat (cukup jalankan di terminal baru):" -ForegroundColor Yellow
        Write-Host "  winget install Cloudflare.cloudflared" -ForegroundColor Cyan
        Write-Host "  ATAU: winget install ngrok.ngrok`n" -ForegroundColor Cyan
        Write-Host "Server tetap dapat diakses di Wi-Fi lokal: http://$LocalIP`:5000" -ForegroundColor Green
    }
} elseif ($Choice -eq "2") {
    $Env:HOST = "0.0.0.0"
    Write-Host "`n[INFO] Server berjalan dalam mode LAN Wi-Fi Lokal." -ForegroundColor Cyan
    Write-Host "Akses dari perangkat lain di Wi-Fi yang sama: http://$LocalIP`:5000" -ForegroundColor Green
} else {
    $Env:HOST = "127.0.0.1"
    Write-Host "`n[INFO] Server berjalan dalam mode Localhost Only (http://127.0.0.1:5000)." -ForegroundColor Gray
}

Write-Host "`n=========================================================================" -ForegroundColor Cyan
Write-Host "   MEMULAI FLASK APP (http://$($Env:HOST):$($Env:PORT))..." -ForegroundColor Green
Write-Host "   Tekan CTRL+C untuk menghentikan server." -ForegroundColor Yellow
Write-Host "=========================================================================`n" -ForegroundColor Cyan

python web_app.py
