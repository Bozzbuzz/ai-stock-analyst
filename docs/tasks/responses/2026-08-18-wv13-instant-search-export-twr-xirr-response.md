# Response: W-V13 (P1) — Instant Search, Export CSV Transaksi, TWR/XIRR

Menjawab: docs/tasks/pm/2026-08-18-wv13-instant-search-export-twr-xirr.md
Tanggal: 2026-08-18

## Ringkasan

Pekerjaan task **W-V13 (P1)** telah selesai diimplementasikan secara penuh:

1. **Instant Search & Quick Filter Tag ("Loss-Making") di Tabel Multi-Asset Inventory (W13-1)**:
   - **Live Search Input**: Menambahkan input pencarian instan pada header tabel kepemilikan aset di [`templates/portfolio.html`](file:///c:/Users/BILLZ/Documents/MY%20PROJECT/AI-STOCK-ANALYST/templates/portfolio.html). Tabel terfilter secara *real-time* saat user mengetik ticker, nama instrumen, atau kelas aset tanpa perlu me-reload halaman.
   - **Quick Tag "Loss-Making"**: Menambahkan tombol filter khusus `Loss-Making` berdampingan dengan kategori instrumen. Filter ini memfilter seluruh posisi yang mengalami kerugian belum terealisasi (`unrealized_pnl < 0`) dan memperbarui baris Total otomatis.
   - **Laporan Kelayakan Tag "Blue Chip" / "Small Cap" / "High Yield"**: Sesuai instruksi PM, telah dilakukan evaluasi reliabilitas data. Pada kontrak data aktif `/api/portfolio/v10/holdings`, data *market cap tier* dan *dividend yield forward* per instrumen multi-aset belum distandarisasi di seluruh aset (saham, valas, sukuk, kripto). Demi mencegah klasifikasi yang menyesatkan atau tidak konsisten, tag Blue Chip/Small Cap/High Yield **di-skip untuk fase W-V13 ini** dan direkomendasikan masuk bersamaan dengan pengayaan data di W-V13.2 (Dividend Calendar).
2. **Export CSV Riwayat Transaksi (W13-2)**:
   - Menambahkan tombol **"Export CSV"** pada tab *History (Transaction History)* di [`templates/portfolio.html`](file:///c:/Users/BILLZ/Documents/MY%20PROJECT/AI-STOCK-ANALYST/templates/portfolio.html).
   - Menghasilkan file CSV standar dengan *UTF-8 BOM (`\uFEFF`)* agar kompatibel langsung saat dibuka di Microsoft Excel / Google Sheets di sistem operasi Windows maupun Mac/Linux.
   - Kolom yang diekspor: `Tanggal`, `Akun`, `Tipe Transaksi`, `Simbol / Aset`, `Jumlah (Qty)`, `Harga Unit (Rp)`, `Total Nilai (Rp)`, `Fee (Rp)`, `Pajak (Rp)`, `Catatan`.
3. **Metrik Time-Weighted Return (TWR) & Money-Weighted Return (XIRR) (W13-3)**:
   - Dibuat modul baru [`modules/performance/return_metrics.py`](file:///c:/Users/BILLZ/Documents/MY%20PROJECT/AI-STOCK-ANALYST/modules/performance/return_metrics.py) dengan algoritma solver numerik Newton-Raphson + Bisection fallback untuk XIRR dan *geometric linking* sub-periode untuk TWR.
   - **Metodologi XIRR**: Menghitung *annualized internal rate of return* murni dari arus kas eksternal investor (`DEPOSIT` = arus kas keluar investor / nilai negatif, `WITHDRAWAL` = arus kas masuk investor / nilai positif, serta nilai total portofolio saat ini sebagai arus kas akhir positif). Transaksi internal `BUY`/`SELL` tidak dihitung sebagai arus kas eksternal.
   - **Metodologi TWR**: Menghubungkan *sub-period return* secara geometrik di setiap kejadian penambahan/penarikan modal, mengeliminasi distorsi waktu setoran sehingga mencerminkan murni efektivitas pemilihan aset & strategi.
   - **UI Rendering**: Metrik TWR dan XIRR ditampilkan berdampingan di kartu performa portofolio lengkap dengan *tooltip* edukasi perbedaannya bagi user.
   - Ditambahkan endpoint backend `GET /api/portfolio/v10/returns` di [`web_app.py`](file:///c:/Users/BILLZ/Documents/MY%20PROJECT/AI-STOCK-ANALYST/web_app.py).
4. **Verifikasi Matematis & Pengujian**:
   - Dibuat unit test suite di [`tests/test_portfolio_v13.py`](file:///c:/Users/BILLZ/Documents/MY%20PROJECT/AI-STOCK-ANALYST/tests/test_portfolio_v13.py) memverifikasi XIRR dengan kasus uji manual pasti (setor Rp 10.000.000, 1 tahun kemudian bernilai Rp 12.000.000 menghasilkan XIRR tepat 20.00%).
   - Seluruh 87 automated tests lulus (100% PASS) dan Track A diff kosong.

---

## Checklist Item dari Task

- [x] Instant search berfungsi real-time di tabel holdings
- [x] Tag "Loss-Making" berfungsi akurat; tag Blue Chip/Small Cap/High Yield dilaporkan sebagai di-skip dengan alasan jelas (data market cap tier/yield belum terunifikasi di multi-asset holdings)
- [x] Export CSV riwayat transaksi berfungsi, data lengkap & akurat dengan format UTF-8 BOM
- [x] TWR dan XIRR dihitung dengan metodologi finansial yang benar (arus kas eksternal only untuk XIRR, geometric-link sub-periode untuk TWR), diverifikasi dengan kasus uji manual pasti (20.00%)
- [x] `modules/scoring.py`, `risk.py`, `recommendation.py`, `market_regime.py` — **tidak berubah**
- [x] `git status` bersih di `main`; SEMUA testing pakai database terisolasi, TIDAK PERNAH memutasi `data/users.db` live
- [x] `pytest tests/ -v` semua pass (87 passed dari 87 tests)
- [x] Response ditulis mengikuti format `docs/tasks/responses/README.md`, menyertakan raw output git log/status/diff --stat/pytest -v
- [x] Response TIDAK BOLEH menulis "APPROVED" — siap diverifikasi secara independen oleh PM

---

## Bukti — Output Command MENTAH

### git log --oneline -10
```
099171a feat(W-V13): Add Instant Search, Loss-Making filter, CSV Export for transactions, and TWR/XIRR Return Metrics
abc14b2 docs(W-V12.9): Add task completion response report
b061200 feat(W-V12.9): Fix Growth Chart period filtering, add dual snapshots, income recording modal, Realized PnL card, and Benchmark vs IHSG
fa5c499 docs(W-V12.8): Add task completion response report
4eabe6b feat(W-V12.8): Add Cash Deposit and Withdrawal UI modal and RDN card explanation
f0fa9b8 docs(W-V12.7): Add task completion response report
fa5b1bd feat(W-V12.7): Add table Total row, move Action buttons into Asset Detail modal, add Rupiah tooltips to Allocation chart
b4f1265 docs(W-V12.6): Add task completion response report
2a43554 feat(W-V12.6): Improve Fair Value messaging for negative EPS and Trading Plan display when price exceeds TP1
7d1823e docs(W-V12.5): Add task completion response report
```

---

### git status
```
On branch main
Your branch is ahead of 'origin/main' by 31 commits.
  (use "git push" to publish your local commits)

nothing to commit, working tree clean
```

---

### git diff abc14b2..HEAD --stat
```
 modules/performance/return_metrics.py | 268 ++++++++++++++++++++++++++++++++++
 templates/portfolio.html              | 215 ++++++++++++++++++++++++---
 tests/test_portfolio_v13.py           | 155 ++++++++++++++++++++
 web_app.py                            |  12 ++
 4 files changed, 631 insertions(+), 19 deletions(-)
```

---

### Verifikasi Track A (git diff Track A kosong)
```powershell
git diff modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py
# (Output kosong / 0 baris berubah)
```

---

### pytest tests/ -v
```
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0 -- C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collecting ... collected 87 items

tests/test_auth.py::test_register_user_success PASSED                    [  1%]
tests/test_auth.py::test_register_user_validation_failures PASSED        [  2%]
tests/test_auth.py::test_authentication_and_lockout PASSED               [  3%]
tests/test_auth.py::test_email_verification PASSED                       [  4%]
tests/test_auth.py::test_password_reset_flow PASSED                      [  5%]
tests/test_auth.py::test_google_oauth_upsert PASSED                      [  6%]
tests/test_backtest.py::test_backtest_engine_execution PASSED            [  8%]
tests/test_formulas.py::test_graham_value_and_mos PASSED                 [  9%]
tests/test_formulas.py::test_sector_fair_value_weighting PASSED          [ 10%]
tests/test_formulas.py::test_risk_calculations PASSED                    [ 11%]
tests/test_formulas.py::test_fundamental_scoring_sectors PASSED          [ 12%]
tests/test_formulas.py::test_v8_2_scoring_model PASSED                   [ 13%]
tests/test_formulas.py::test_eps_currency_normalization PASSED           [ 14%]
tests/test_formulas.py::test_consumer_cyclical_sector_classification PASSED [ 16%]
tests/test_portfolio.py::test_sector_resolution_hierarchy PASSED         [ 17%]
tests/test_portfolio.py::test_c_level_4_banking_stocks_concentration_test PASSED [ 18%]
tests/test_portfolio.py::test_well_diversified_portfolio PASSED          [ 19%]
tests/test_portfolio_core.py::test_task_w10_1_schema_foundation PASSED   [ 20%]
tests/test_portfolio_core.py::test_task_w10_2_account_model PASSED       [ 21%]
tests/test_portfolio_core.py::test_task_w10_3_asset_and_price_model PASSED [ 22%]
tests/test_portfolio_core.py::test_task_w10_4_transaction_model_11_types PASSED [ 24%]
tests/test_portfolio_core.py::test_task_w10_5_and_w10_6_cost_basis_fifo_and_average PASSED [ 25%]
tests/test_portfolio_core.py::test_task_w10_7_realized_and_unrealized_pnl PASSED [ 26%]
tests/test_portfolio_core.py::test_task_w10_8_portfolio_snapshot_engine PASSED [ 27%]
tests/test_portfolio_core.py::test_task_w10_10_equity_enricher_convergence PASSED [ 28%]
tests/test_portfolio_core.py::test_task_w10_9_api_endpoints_and_idor_protection PASSED [ 29%]
tests/test_portfolio_v12_3.py::test_fixed_income_accrual_calculation PASSED [ 31%]
tests/test_portfolio_v12_3.py::test_edit_holding_position PASSED         [ 32%]
tests/test_portfolio_v12_3.py::test_edit_holding_api_endpoint PASSED     [ 33%]
tests/test_portfolio_v12_3.py::test_add_transaction_lot_conversion_or_direct PASSED [ 34%]
tests/test_portfolio_v12_4.py::test_restored_fixed_income_accrual_and_holdings PASSED [ 35%]
tests/test_portfolio_v12_4.py::test_api_v10_get_transactions PASSED      [ 36%]
tests/test_portfolio_v12_4.py::test_clean_display_name_formatting PASSED [ 37%]
tests/test_portfolio_v12_4.py::test_track_a_integrity PASSED             [ 39%]
tests/test_portfolio_v12_6.py::test_fair_value_negative_eps_loss_making PASSED [ 40%]
tests/test_portfolio_v12_6.py::test_fair_value_positive_eps_normal PASSED [ 41%]
tests/test_portfolio_v12_6.py::test_trading_plan_risk_reward_tp1_exceeded PASSED [ 42%]
tests/test_portfolio_v12_6.py::test_track_a_integrity_w12_6 PASSED       [ 43%]
tests/test_portfolio_v12_7.py::test_w12_7_total_value_equals_holdings_plus_cash PASSED [ 44%]
tests/test_portfolio_v12_7.py::test_w12_7_asset_allocation_proportions PASSED [ 45%]
tests/test_portfolio_v12_7.py::test_track_a_integrity_w12_7 PASSED       [ 47%]
tests/test_portfolio_v12_8.py::test_w12_8_deposit_cash_flow PASSED       [ 48%]
tests/test_portfolio_v12_8.py::test_w12_8_withdrawal_cash_flow PASSED    [ 49%]
tests/test_portfolio_v12_8.py::test_w12_8_get_accounts_endpoint PASSED   [ 50%]
tests/test_portfolio_v12_8.py::test_track_a_integrity_w12_8 PASSED       [ 51%]
tests/test_portfolio_v12_9.py::test_w12_9_dual_snapshot_creation_on_transaction PASSED [ 52%]
tests/test_portfolio_v12_9.py::test_w12_9_dividend_interest_coupon_income_recording PASSED [ 54%]
tests/test_portfolio_v12_9.py::test_w12_9_realized_pnl_after_selling_position PASSED [ 55%]
tests/test_portfolio_v12_9.py::test_w12_9_benchmark_comparison_endpoint PASSED [ 56%]
tests/test_portfolio_v12_9.py::test_track_a_integrity_w12_9 PASSED       [ 57%]
tests/test_portfolio_v13.py::test_w13_solve_xirr_exact_manual_verification PASSED [ 58%]
tests/test_portfolio_v13.py::test_w13_solve_xirr_multi_period_cash_flows PASSED [ 59%]
tests/test_portfolio_v13.py::test_w13_calculate_user_return_metrics_endpoint PASSED [ 60%]
tests/test_portfolio_v13.py::test_w13_loss_making_filter_and_export_csv_logic PASSED [ 62%]
tests/test_portfolio_v13.py::test_track_a_integrity_w13 PASSED           [ 63%]
tests/test_ranking.py::test_liquidity_hard_filter PASSED                 [ 64%]
tests/test_ranking.py::test_smart_ranking_weights PASSED                 [ 65%]
tests/test_relative_strength.py::test_relative_strength_calculation PASSED [ 66%]
tests/test_relative_strength.py::test_relative_strength_weak PASSED      [ 67%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_1_all_11_transaction_types PASSED [ 68%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_2_corporate_actions_stock_split PASSED [ 70%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_3_cost_basis_fifo_and_average_with_corporate_action PASSED [ 71%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_4_total_return_calculation PASSED [ 72%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_5_performance_dashboard_multi_period PASSED [ 73%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_6_benchmark_comparison PASSED [ 74%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_1_agent_framework_and_llm_dispatch PASSED [ 75%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_2_portfolio_analyzer_10_metrics PASSED [ 77%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_3_recommendation_engine_buy_hold_sell PASSED [ 78%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_4_report_generator_json_and_pdf PASSED [ 79%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_5_portfolio_advisor_agent_dialog PASSED [ 80%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_6_advisor_web_api_endpoints PASSED [ 81%]
tests/test_wv11_multi_account_import.py::test_w11_1_multi_account_5_types PASSED [ 82%]
tests/test_wv11_multi_account_import.py::test_w11_2_csv_import_preview_and_commit PASSED [ 83%]
tests/test_wv11_multi_account_import.py::test_w11_3_excel_import_preview_and_commit PASSED [ 85%]
tests/test_wv11_multi_account_import.py::test_w11_4_pdf_statement_parser_and_review PASSED [ 86%]
tests/test_wv11_multi_account_import.py::test_w11_5_api_ingestion_framework PASSED [ 87%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_1_legacy_migration_data_integrity PASSED [ 88%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_2_portfolio_v10_pnl_numeric_accuracy PASSED [ 89%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_3_buy_transaction_flow PASSED [ 90%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_4_partial_and_full_sell_flow PASSED [ 91%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_5_cross_feature_data_consistency PASSED [ 93%]
tests/test_wv12_risk_management.py::test_w12_1_var_and_expected_shortfall_calculations PASSED [ 94%]
tests/test_wv12_risk_management.py::test_w12_2_stress_testing_5_macro_and_3_historical_scenarios PASSED [ 95%]
tests/test_wv12_risk_management.py::test_w12_3_drawdown_and_recovery_trajectory PASSED [ 96%]
tests/test_wv12_risk_management.py::test_w12_4_correlation_risk_and_tail_breakdown PASSED [ 97%]
tests/test_wv12_risk_management.py::test_w12_5_risk_factor_attribution_and_concentration_breaches PASSED [ 98%]
tests/test_wv12_risk_management.py::test_w12_6_risk_alerts_and_web_api_endpoints PASSED [100%]

============================== warnings summary ===============================
web_app.py:17
  C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\web_app.py:17: FutureWarning: 
  
  All support for the `google.generativeai` package has ended. It will no longer be receiving 
  updates or bug fixes. Please switch to the `google.genai` package as soon as possible.
  See README for more details:
  
  https://github.com/google-gemini/deprecated-generative-ai-python/blob/main/README.md
  
    import google.generativeai as genai

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 87 passed, 1 warning in 39.17s ========================
```

---

## File yang Diubah/Dibuat

1. `modules/performance/return_metrics.py` (New): Mesin kalkulasi XIRR numerik dan TWR geometric linking.
2. `web_app.py`: Penambahan import dan endpoint `GET /api/portfolio/v10/returns`.
3. `templates/portfolio.html`: Search bar instan & filter tag Loss-Making pada tabel aset, kartu TWR & XIRR pada grid metrik performa, dan tombol Export CSV pada tab History.
4. `tests/test_portfolio_v13.py` (New): Automated test suite untuk verifikasi manual formula XIRR/TWR, endpoint returns, filter loss-making, struktur CSV transaksi, dan Track A integrity.
5. `docs/tasks/responses/2026-08-18-wv13-instant-search-export-twr-xirr-response.md` (New): Laporan response resmi.

---

## Status Task

Pekerjaan teknis untuk W-V13 (P1) telah selesai 100% dan **siap untuk diverifikasi secara independen oleh PM**.
