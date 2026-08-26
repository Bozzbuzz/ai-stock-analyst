# Panduan Menjadikan Laptop sebagai Cloud VPS Remote Server

Panduan ini menjelaskan cara mengoperasikan laptop Anda seperti **Cloud VPS Server** menggunakan script otomatis `start_app.bat` atau `start_app.ps1`, sehingga web aplikasi **AI-Stock-Analyst** dapat diakses dari jaringan manapun di seluruh dunia (HP, Tablet, Laptop lain di mana saja).

---

## 🚀 Cara Menjalankan Server

### Opsi A: Menggunakan Batch Script (Paling Mudah)
1. Buka folder project ini di Windows Explorer.
2. Klik 2x file **`start_app.bat`**.
3. Pilih opsi **`[1] PUBLIC CLOUD TUNNEL`**.

### Opsi B: Menggunakan PowerShell
1. Buka PowerShell di folder project.
2. Jalankan perintah:
   ```powershell
   .\start_app.ps1
   ```

---

## 🌐 1. Akses dari mana saja di Internet (Public Tunnel)

### Metode 1: Cloudflare Tunnel (Gratis, Tanpa Batasan, Tanpa Port Forwarding)
Cloudflare Tunnel membuat koneksi HTTPS aman langsung dari laptop Anda ke jaringan global Cloudflare tanpa perlu membuka IP Publik atau port router.

1. **Instalasi (Cukup 1x)**:
   Buka Terminal/PowerShell lalu ketik:
   ```powershell
   winget install Cloudflare.cloudflared
   ```
2. **Cara Kerja**:
   Saat Anda menjalankan `start_app.bat` (Opsi 1), script akan otomatis mendeteksi `cloudflared` dan membuka Public Tunnel.
   Di jendela Cloudflare Tunnel, Anda akan mendapatkan URL HTTPS gratis, contoh:
   `https://random-subdomain.trycloudflare.com`
3. Salin URL tersebut dan buka di browser HP/Tablet dari koneksi internet apa pun (4G/5G, Wi-Fi Kantor, luar kota).

### Metode 2: Ngrok (Alternatif Public Tunnel)
1. **Instalasi**:
   ```powershell
   winget install ngrok.ngrok
   ```
2. **Cara Kerja**:
   Jalankan `start_app.bat` (Opsi 1). Script akan mendeteksi `ngrok` dan memberikan URL publik seperti:
   `https://xxxx.ngrok-free.app`

---

## 📱 2. Akses dari Jaringan Wi-Fi Lokal (LAN)

Jika HP/Tablet berada di Wi-Fi yang sama dengan laptop:
1. Pilih **Opsi `[2] LAN / WI-FI LOKAL`** saat startup.
2. Akses alamat IP Lokal laptop Anda dari browser HP:
   ```text
   http://<IP_LAPTOP_ANDA>:5000
   ```
   *(Contoh: `http://192.168.1.15:5000`)*

---

## 🛡️ Keamanan & Tips Cloud VPS Laptop
- **Auto-Sleep Window**: Pastikan laptop Anda disetel agar tidak *Sleep* saat layar ditutup (di Power Options Windows -> *Choose what closing the lid does* -> *Do nothing*).
- **Session Auth**: Seluruh endpoint API dan halaman aplikasi tetap membutuhkan Login (`@login_required`), sehingga data finansial Anda tetap aman dan terisolasi secara multi-user.
