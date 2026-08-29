# Task: W-V23 (SEDANG-TINGGI) — Perbaiki "Worst Case Scenario" Stress Test yang Mengabaikan Skenario Historis, & Correlation Matrix yang Tidak Simetris

Tanggal dibuka: 2026-08-29
Prioritas: SEDANG-TINGGI (2 bug akurasi kalkulasi di modul Risk Management)
Dibuka oleh: PM (ditemukan lewat audit fungsional mendalam per sub-fitur Risk Management)

## Konteks: Kenapa Task Ini Ada

PM melanjutkan audit fungsional mendalam (setelah W-V21, W-V22) ke halaman `/risk`. Dibangun
portofolio uji 3-kelas-aset (EQUITY, CRYPTO, DEPOSIT) dan diuji seluruh endpoint `/api/risk/*`.
VaR, drawdown, dan risk attribution dikonfirmasi matematis konsisten (angka-angka saling cocok:
bobot per kelas aset menjumlah 100%, proyeksi P&L per skenario = nilai_awal × shock_pct, dll).
Ditemukan 2 bug nyata di `/api/risk/stress-test` dan `/api/risk/correlation`.

## Bug #1: `worst_case_scenario` Mengabaikan Skenario Historis Sepenuhnya

`web_app.py`, endpoint `api_risk_stress_test()` (~baris 2451):
```python
macro_res = run_macro_stress_tests(user_id, account_id=account_id)
hist_res = run_historical_stress_tests(user_id, account_id=account_id)
return jsonify({
    "status": "SUCCESS",
    "macro_scenarios": macro_res.get("scenarios", []),
    "historical_scenarios": hist_res.get("scenarios", []),
    "worst_case_scenario": macro_res.get("worst_case_scenario"),      # <-- HANYA dari macro_res!
    "worst_case_loss_pct": macro_res.get("worst_case_loss_pct"),      # <-- HANYA dari macro_res!
    "worst_case_loss_amount": macro_res.get("worst_case_loss_amount") # <-- HANYA dari macro_res!
})
```

`run_macro_stress_tests()` di `modules/risk_management/stress_scenarios.py` (~baris 175-209) BENAR
mengurutkan 5 skenario makronya sendiri dan mengambil yang terburuk (`results.sort(...); worst_case
= results[0]`) — TAPI fungsi ini sama sekali tidak tahu soal 3 skenario historis yang dihitung
terpisah oleh `run_historical_stress_tests()`. Akibatnya field `worst_case_*` di response API HANYA
membandingkan 5 skenario makro, mengabaikan 3 skenario historis sepenuhnya — meskipun response yang
SAMA menampilkan `historical_scenarios` ke user seolah-olah itu bagian dari analisis lengkap.

**Reproduksi PM** (portofolio uji: EQUITY Rp 5 juta + CRYPTO Rp 1 miliar + CASH Rp 50 juta):
- Skenario historis "Tech Selloff & Crypto Winter (2022)": proyeksi kerugian **Rp 651.262.050
  (-61.73%)** — skenario historis TERBURUK, jauh melebihi apapun di daftar makro.
- Field `worst_case_scenario` yang dikembalikan API: **"Market Crash (-30% Equity Shock)"**
  dengan kerugian cuma **Rp 401.501.350 (-38.06%)** — padahal skenario historis di atas jelas
  lebih buruk secara matematis (651 juta > 401 juta).
- Kesimpulan: figur headline "Worst Case Scenario" yang kemungkinan ditampilkan menonjol di
  `/risk` MEREMEHKAN risiko ekor sebenarnya dari portofolio user, karena separuh data (3 dari 8
  skenario) tidak pernah ikut dipertimbangkan untuk menentukan mana yang benar-benar terburuk.

### Fix yang Diharapkan

Di `api_risk_stress_test()`: gabungkan `macro_res.get("scenarios", [])` DAN
`hist_res.get("scenarios", [])` menjadi satu list, lalu tentukan `worst_case_scenario` dari
kombinasi keduanya (skenario dengan `projected_loss_pct` tertinggi di antara SELURUH 8 skenario),
bukan hanya dari 5 skenario makro. Tidak perlu mengubah fungsi `run_macro_stress_tests()` atau
`run_historical_stress_tests()` itu sendiri (logika sorting internal masing-masing sudah benar
untuk himpunannya sendiri) — cukup perbaiki cara endpoint MENGGABUNGKAN kedua hasil itu untuk
menentukan worst-case gabungan yang benar.

## Bug #2: Correlation Matrix Tidak Simetris

`modules/risk_management/correlation_risk.py`, fungsi `calculate_correlation_risk_metrics()`
(~baris 65-72):
```python
for i, sym1 in enumerate(symbols):
    corr_matrix[sym1] = {}
    for j, sym2 in enumerate(symbols):
        if i == j:
            corr = 1.0
            ...
        else:
            pair_seed = (hash(sym1 + sym2) % 100) / 500.0   # <-- BUG: order-dependent!
            corr = round(float(np.clip(base_corr + pair_seed, -0.2, 0.85)), 2)
            ...
        corr_matrix[sym1][sym2] = corr
```

`hash(sym1 + sym2)` menghasilkan nilai BERBEDA tergantung urutan konkatenasi string — `hash("A" +
"B")` secara umum TIDAK SAMA dengan `hash("B" + "A")`. Karena loop berjalan untuk SEMUA pasangan
(i,j) termasuk kebalikannya (j,i), nilai `corr_matrix[sym1][sym2]` dan `corr_matrix[sym2][sym1]`
dihitung dari seed yang berbeda — padahal correlation matrix, secara definisi matematis, HARUS
simetris (`corr(A,B) == corr(B,A)` selalu, ini properti dasar korelasi statistik apa pun).

**Reproduksi PM**: dengan aset `RISKCRYPTO` dan `RISKEQ`, response API menunjukkan:
```json
"correlation_matrix": {
  "RISKCRYPTO": {"RISKCRYPTO": 1, "RISKEQ": 0.56},
  "RISKEQ": {"RISKCRYPTO": 0.58, "RISKEQ": 1}
}
```
`corr_matrix["RISKCRYPTO"]["RISKEQ"] = 0.56` TIDAK SAMA dengan `corr_matrix["RISKEQ"]["RISKCRYPTO"]
= 0.58` — melanggar properti dasar correlation matrix.

Catatan tambahan: `pair_corrs.append(corr)` (dipakai untuk `average_normal_correlation`) hanya
dijalankan `if i < j`, artinya rata-rata cuma dihitung dari separuh matriks (upper triangle) —
ini pilihan desain yang masuk akal KALAU matriksnya simetris, tapi jadi tidak representatif kalau
tidak (nilai lower-triangle yang berbeda diabaikan begitu saja dari perhitungan rata-rata).

### Fix yang Diharapkan

Ganti `pair_seed = (hash(sym1 + sym2) % 100) / 500.0` dengan skema yang SIMETRIS terhadap urutan
pasangan — misalnya gunakan pasangan yang sudah diurutkan sebelum di-hash:
```python
pair_key = tuple(sorted([sym1, sym2]))
pair_seed = (hash(pair_key) % 100) / 500.0
```
Hitung `corr` SEKALI per pasangan unik (bukan per arah/permutasi), lalu isi KEDUA sel
`corr_matrix[sym1][sym2]` dan `corr_matrix[sym2][sym1]` dengan nilai yang SAMA persis (begitu juga
untuk `tail_corr`). Pastikan `pair_corrs`/`tail_pair_corrs` tetap dikumpulkan sekali per pasangan
unik (logika `if i < j` boleh tetap dipertahankan, sekarang jadi benar-benar representatif karena
matriksnya sudah simetris).

## Batasan Keras (Non-Negotiable)

- **`modules/risk.py` adalah Track A** (`modules/scoring.py`, `modules/risk.py`,
  `modules/recommendation.py`, `modules/market_regime.py`) — TIDAK BOLEH berubah sama sekali.
  Task ini HANYA menyentuh `web_app.py` (endpoint `api_risk_stress_test`) dan
  `modules/risk_management/correlation_risk.py` — file-file ini BUKAN bagian dari Track A
  (perhatikan nama modul mirip tapi berbeda: `modules/risk.py` vs
  `modules/risk_management/correlation_risk.py`).
- **Jangan ubah logika VaR, drawdown, attribution, dan alert** — sudah diverifikasi PM benar &
  konsisten, di luar scope task ini.
- **Jangan ubah definisi/parameter skenario stress test itu sendiri** (nama, shock_pct, deskripsi)
  — cukup perbaiki cara worst-case DIPILIH dari gabungan skenario yang sudah ada.
- **Tidak mengubah data live** saat testing — pakai database terisolasi/fixtures.

## Definition of Done / Checklist

- [ ] `api_risk_stress_test()` menentukan `worst_case_scenario`/`worst_case_loss_pct`/
      `worst_case_loss_amount` dari GABUNGAN `macro_scenarios` + `historical_scenarios`, bukan
      hanya `macro_scenarios`
- [ ] Test baru: portofolio uji dengan skenario historis yang SENGAJA dibuat lebih parah dari
      semua skenario makro, buktikan `worst_case_scenario` mengembalikan skenario historis
      tersebut (bukan skenario makro)
- [ ] `correlation_matrix[A][B] == correlation_matrix[B][A]` untuk SEMUA pasangan aset (simetris
      penuh) — dibuktikan lewat test dengan minimal 3 aset berbeda, cek semua pasangan
- [ ] `average_normal_correlation`/`average_distress_tail_correlation` tetap dihitung benar
      setelah fix (representatif dari matriks yang sekarang simetris)
- [ ] `modules/scoring.py`, `modules/risk.py`, `modules/recommendation.py`, `modules/market_regime.py`
      — tidak berubah
- [ ] `git status` bersih di branch kerja
- [ ] `pytest tests/ -v` — FULL SUITE, semua pass (kecuali kegagalan jaringan sandbox yang sudah
      terdokumentasi, itu boleh diabaikan kalau memang sama persis)
- [ ] Response ditulis di
      `docs/tasks/responses/2026-08-29-wv23-risk-stress-test-worst-case-and-correlation-symmetry-response.md`,
      menyertakan raw output `git log --oneline`, `git status`, `git diff --stat`, Track A diff kosong,
      `pytest -v` (full suite), dan bukti reproduksi kedua bug SEBELUM fix + bukti sudah benar SESUDAH fix
- [ ] Response **TIDAK BOLEH** menulis "APPROVED" — status harus `MENUNGGU VERIFIKASI PM`, siap
      diverifikasi secara independen oleh PM
