# Task: W-V28 (SEDANG) — Market Intelligence: Fetch Resilience & Timeout Handling

Tanggal dibuka: 2026-09-19
Prioritas: SEDANG (production reliability — sandbox memblokir yfinance, CI/CD brittleness)
Dibuka oleh: PM (follow-up dari W-V26 live data implementation)

## Konteks: Kenapa Task Ini Ada

W-V26 mengimplementasikan live macro asset fetch via yfinance, tetapi production reliability bergantung sepenuhnya pada ketersediaan yfinance. Di sandbox environment ini (tempat CI/CD berjalan), yfinance diblokir total sehingga `fetch_macro_assets_data()` selalu fall back ke static baseline — tidak ada cara untuk memverifikasi behavior retry/timeout logic tanpa mengubah environment.

Task ini fokus pada **resiliensi fetch** agar sistem:
1. **Retry otomatis** dengan exponential backoff untuk temporary network blips (tidak langsung fallback)
2. **Timeout guard** mencegah request yfinance dari menggantung selamanya
3. **Data freshness tracking** agar user/API konsumen tahu apakah data itu live atau fallback
4. **Provider strategy bertingkat** (yfinance → Frankfurter API untuk FX → hardcoded baseline)

## Fix yang Diharapkan

### **Bagian A: Retry Logic & Timeout Guard**

Ubah `fetch_macro_assets_data()` untuk:
1. Implementasikan retry dengan exponential backoff sebelum fallback:
   - Coba #1: 1s timeout
   - Coba #2: 2s timeout (jika coba #1 fail)
   - Coba #3: 4s timeout (jika coba #2 fail)
   - Fallback ke static baseline (jika ketiga coba fail)

2. Gunakan `requests.Timeout` atau `yfinance.download(..., timeout=...)` untuk enforce timeout hard limit per attempt (jangan pakai default 30s)

3. Log setiap retry attempt (warning level) dan final fallback (info level) untuk debugging

### **Bagian B: Data Freshness Metadata**

Tambahkan ke response setiap macro asset:
```python
{
    "symbol": "USD/IDR",
    "value": "16,850",
    "is_live": True,
    "data_age_seconds": 45,  # Detik sejak fetch terakhir berhasil
    "fetch_success": True,
    "source": "Yahoo Finance (Live)"
}
```

Ketika fallback:
```python
{
    "symbol": "COAL (NEWC)",
    "value": "$134.50",
    "is_live": False,
    "data_age_seconds": None,  # Tidak applicable untuk static
    "fetch_success": False,    # Atau True tapi dari fallback provider
    "source": "Acuan Pasar / Offline"
}
```

### **Bagian C (Opsional): Provider Strategy Bertingkat**

Jika time permit, implementasikan fallback provider untuk FX rate (`USDIDR=X`):
1. Primary: yfinance `USDIDR=X`
2. Secondary: Frankfurter API (free, no auth, coverage semua pair major FX)
3. Tertiary: hardcoded baseline

Pertahankan yfinance sebagai primary untuk semua simbol lain (commodities, indices, crypto).

## Track A Protection

- `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py` tidak boleh diubah sama sekali.
- Perubahan HANYA di `modules/market_intelligence.py` dan test baru.

## Definition of Done / Checklist

- [ ] `fetch_macro_assets_data()` mengimplementasikan retry dengan exponential backoff (3 coba sebelum fallback)
- [ ] Timeout guard diterapkan per attempt (5s max per call, bukan 30s default)
- [ ] Response API mencakup `data_age_seconds` dan `fetch_success` flag untuk setiap asset
- [ ] Fallback provider strategy (Frankfurter + hardcoded) untuk FX rate optional tetapi recommended
- [ ] Logging untuk retry attempts & fallback triggers (debug/info level)
- [ ] Test baru memverifikasi:
  - [ ] Retry logic berjalan saat timeout simulasi
  - [ ] Data freshness timestamp ter-update setelah fetch sukses
  - [ ] Fallback ditandai transparan (`is_live: false`, `fetch_success: false`)
  - [ ] All 13 macro assets rendered dengan metadata lengkap
- [ ] Track A modules kosong via `git diff`
- [ ] Sandbox-compatible: mock yfinance timeout untuk CI/CD testing (jangan reliance pada actual yfinance availability)
- [ ] `git status` bersih
- [ ] Response ditulis di `docs/tasks/responses/2026-09-19-wv28-market-intelligence-fetch-resilience-response.md`, menyertakan raw output `git log`, `git status`, `git diff --stat`, Track A diff kosong, dan bukti retry logic (captured log output dari test simulasi timeout)
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`
