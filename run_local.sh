#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

echo "Installing/Updating dependencies..."
venv/bin/python -m pip install -q -r requirements.txt

LAN_IP=$(hostname -I 2>/dev/null | awk '{print $1}')
if [ -z "$LAN_IP" ]; then
    LAN_IP=$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo "IP-TIDAK-DITEMUKAN")
fi

echo
echo "===================================================="
echo "  AKSES DARI KOMPUTER INI:"
echo "  http://127.0.0.1:5000/"
echo
echo "  AKSES DARI IPAD / HP (WiFi yang sama):"
echo "  http://${LAN_IP}:5000/"
echo
echo "  Tekan Ctrl+C untuk menghentikan server."
echo "===================================================="
echo

venv/bin/python web_app.py
