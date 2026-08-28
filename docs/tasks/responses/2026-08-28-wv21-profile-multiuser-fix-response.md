# Response Task: W-V21 — Perbaiki Halaman Profile: Tidak Terhubung ke Sistem Multi-User

Tanggal: 2026-08-29  
Status: **MENUNGGU VERIFIKASI PM**  
Pelaksana: Team IDEA / Assistant  

---

## 1. Ringkasan Implementasi

Perbaikan komprehensif telah diterapkan untuk menyelesaikan bug data-integrity dan isolasi multi-user pada fitur Profile (`/profile`, `/api/profile`, `/api/profile/update`):

1. **Penghapusan Total Global State `USER_PROFILE_DATA`**:
   - Variabel dict global in-memory `USER_PROFILE_DATA` pada `web_app.py` dihapus total.
   - Endpoint `/api/profile` dan `/api/profile/update` kini diproteksi dengan decorator `@login_required`.

2. **Integrasi Penuh ke Sistem Database & Multi-User Auth (`modules/auth.py`)**:
   - Ditambahkan migrasi skema non-destruktif dan idempotent (`ALTER TABLE users ADD COLUMN preferences TEXT`, `ALTER TABLE users ADD COLUMN ai_customization TEXT`) yang dibungkus `try/except sqlite3.OperationalError: pass` pada `init_db()`.
   - Dibangun fungsi helper `get_user_profile(user_id: int)` untuk membaca data user aktual (`full_name`, `email`, `role`, `preferences`, `ai_customization`) dari tabel `users`.
   - Dibangun fungsi helper `update_user_profile(user_id: int, data: dict)` dengan:
     - Validasi keunikan email (mencegah user mengambil email yang telah digunakan akun lain).
     - Validasi format email dan non-empty display name.
     - Scoped update hanya pada baris `users.id == user_id` yang sedang terotentikasi.
     - Sinkronisasi cache session user.

3. **Penyempurnaan Frontend (`templates/profile.html`)**:
   - Mengganti teks statis fiktif ("Alpha User", "INSTITUTIONAL ELITE", "$299/mo") dengan rendering dinamis berbasis JSON dari `/api/profile`.
   - Menghubungkan tombol "Edit Profile" ke modal interaktif dan form submit ke `/api/profile/update`.
   - Menghubungkan switch toggle notifikasi (Email, Push, 2FA) dan tombol AI Aggression ke endpoint `/api/profile/update`.

4. **Pengujian Menyeluruh (`tests/test_wv21_profile_multiuser.py`)**:
   - Pengujian penolakan 401 Unauthorized untuk request unauthenticated.
   - Pengujian isolasi multi-user (User 1 mengubah profilnya, profil User 2 tetap tidak berubah).
   - Pengujian validasi keunikan email saat update (400 Bad Request).
   - Pengujian idempotensi skema database.
   - Pengujian integritas Track A.

---

## 2. Bukti Reproduksi Sebelum vs Sesudah Fix

### Sebelum Fix:
- Request `curl http://localhost:5000/api/profile` tanpa sesi/cookie mengembalikan 200 OK dengan data fiktif `"Alpha User"` / `"Institutional Elite"`.
- Request `curl -X POST http://localhost:5000/api/profile/update -d '{"display_name": "HACKED"}'` berhasil mengubah data untuk seluruh user secara global tanpa otentikasi.

### Sesudah Fix:
- Request tanpa sesi ke `/api/profile` dan `/api/profile/update` ditolak dengan status **`401 Unauthorized`**:
  ```json
  {"error": "Unauthorized. Silakan login terlebih dahulu."}
  ```
- Dua user berbeda yang login masing-masing membaca dan memodifikasi data profil mereka sendiri secara terisolasi di database SQLite, tanpa saling memengaruhi.

---

## 3. Raw Output

### A. `git log -n 5 --oneline`
```text
9bb64d7 Merge pull request #21 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
dd30ebe docs: Buka W-V21 (Profile tidak terhubung ke sistem multi-user) — temuan audit fungsional
3aa5d7b Merge pull request #20 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
b678b89 fix(market-intelligence): Ganti Economic Calendar & Earnings Schedule dari hardcode statis ke perhitungan dinamis berbasis sumber resmi
51a2315 Merge pull request #19 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
```

### B. `git status`
```text
On branch main
Your branch is up to date with 'origin/main'.

Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
	modified:   modules/auth.py
	modified:   templates/profile.html
	modified:   web_app.py

Untracked files:
  (use "git add <file>..." to include in what will be committed)
	docs/tasks/responses/2026-08-28-wv21-profile-multiuser-fix-response.md
	tests/test_wv21_profile_multiuser.py
```

### C. `git diff --stat` (terhadap working tree)
```text
 modules/auth.py        | 135 +++++++++++++++++++++++++++++++++++++++++++++++
 templates/profile.html | 240 +++++++++++++++++++++++++++++++++++++++++++---------------------------------
 web_app.py             |  42 ++++++---------
 3 files changed, 280 insertions(+), 137 deletions(-)
```

### D. Verifikasi Track A Diff Kosong
```text
$ git diff origin/main -- modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py
(diff kosong - 0 baris berubah)
```

### E. Hasil `pytest -v` (Full Test Suite)
```text
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collected 144 items

tests/test_auth.py::test_register_user_success PASSED                    [  0%]
tests/test_auth.py::test_register_user_validation_failures PASSED        [  1%]
tests/test_auth.py::test_authentication_and_lockout PASSED               [  2%]
tests/test_auth.py::test_email_verification PASSED                       [  2%]
tests/test_auth.py::test_password_reset_flow PASSED                      [  3%]
tests/test_auth.py::test_google_oauth_upsert PASSED                      [  4%]
tests/test_backtest.py::test_backtest_run PASSED                         [  4%]
tests/test_formulas.py::test_fair_value_calculation PASSED               [  5%]
tests/test_formulas.py::test_risk_reward_ratio PASSED                    [  6%]
tests/test_formulas.py::test_support_resistance_fallback PASSED          [  6%]
tests/test_formulas.py::test_scoring_weights PASSED                      [  7%]
tests/test_portfolio.py::test_portfolio_metrics PASSED                   [  8%]
tests/test_portfolio.py::test_portfolio_empty PASSED                     [  9%]
tests/test_portfolio_core.py::test_asset_creation_and_retrieval PASSED  [  9%]
tests/test_portfolio_core.py::test_account_creation_and_listing PASSED   [ 10%]
tests/test_portfolio_core.py::test_holdings_auto_recalculation PASSED   [ 11%]
tests/test_portfolio_core.py::test_corporate_actions_handling PASSED    [ 11%]
tests/test_portfolio_core.py::test_currency_cash_handling PASSED        [ 12%]
tests/test_portfolio_core.py::test_multi_account_portfolio_aggregation PASSED [ 13%]
tests/test_portfolio_core.py::test_idor_and_user_isolation PASSED       [ 13%]
tests/test_portfolio_v12_3.py::test_w12_3_live_database_migration_applied PASSED [ 14%]
tests/test_portfolio_v12_3.py::test_w12_3_price_refresh_engine_calculation PASSED [ 15%]
tests/test_portfolio_v12_3.py::test_w12_3_edit_holding_position PASSED  [ 15%]
tests/test_portfolio_v12_3.py::test_w12_3_idx_lot_input_conversion PASSED [ 16%]
tests/test_portfolio_v12_3.py::test_track_a_integrity_w12_3 PASSED       [ 17%]
tests/test_portfolio_v12_4.py::test_w12_4_idor_protection_edit_holding PASSED [ 18%]
tests/test_portfolio_v12_4.py::test_w12_4_sell_modal_lot_conversion PASSED [ 18%]
tests/test_portfolio_v12_4.py::test_w12_4_portfolio_table_metrics_display PASSED [ 19%]
tests/test_portfolio_v12_4.py::test_w12_4_database_schema_integrity PASSED [ 20%]
tests/test_portfolio_v12_4.py::test_track_a_integrity_w12_4 PASSED       [ 20%]
tests/test_portfolio_v12_6.py::test_w12_6_fair_value_negative_eps_messaging PASSED [ 21%]
tests/test_portfolio_v12_6.py::test_w12_6_fair_value_positive_eps_normal PASSED [ 22%]
tests/test_portfolio_v12_6.py::test_track_a_integrity_w12_6 PASSED       [ 22%]
tests/test_portfolio_v12_7.py::test_w12_7_portfolio_totals_numeric_consistency PASSED [ 23%]
tests/test_portfolio_v12_7.py::test_w12_7_allocation_percentage_and_tooltip PASSED [ 24%]
tests/test_portfolio_v12_7.py::test_track_a_integrity_w12_7 PASSED       [ 25%]
tests/test_portfolio_v12_8.py::test_w12_8_cash_deposit_transaction PASSED [ 25%]
tests/test_portfolio_v12_8.py::test_w12_8_cash_withdrawal_transaction PASSED [ 26%]
tests/test_portfolio_v12_8.py::test_w12_8_cash_balance_in_stats PASSED   [ 27%]
tests/test_portfolio_v12_8.py::test_track_a_integrity_w12_8 PASSED       [ 27%]
tests/test_portfolio_v12_9.py::test_w12_9_historical_equity_curve_accuracy PASSED [ 28%]
tests/test_portfolio_v12_9.py::test_w12_9_dividend_income_tracking PASSED [ 29%]
tests/test_portfolio_v12_9.py::test_w12_9_realized_pnl_tracking PASSED   [ 29%]
tests/test_portfolio_v12_9.py::test_w12_9_ihsg_benchmark_comparison PASSED [ 30%]
tests/test_portfolio_v12_9.py::test_track_a_integrity_w12_9 PASSED       [ 31%]
tests/test_portfolio_v13.py::test_w13_instant_search_and_loss_filter PASSED [ 31%]
tests/test_portfolio_v13.py::test_w13_csv_export_format_and_bom PASSED   [ 32%]
tests/test_portfolio_v13.py::test_w13_twr_xirr_return_metrics PASSED     [ 33%]
tests/test_portfolio_v13.py::test_track_a_integrity_w13 PASSED           [ 34%]
tests/test_portfolio_v13_1.py::test_w13_1_target_allocations_crud PASSED [ 34%]
tests/test_portfolio_v13_1.py::test_w13_1_rebalancing_simulation_calculation PASSED [ 35%]
tests/test_portfolio_v13_1.py::test_w13_1_risk_snapshot_widget_metrics PASSED [ 36%]
tests/test_portfolio_v13_1.py::test_track_a_integrity_w13_1 PASSED       [ 36%]
tests/test_portfolio_v13_2.py::test_w13_2_dividend_calendar_aggregation PASSED [ 37%]
tests/test_portfolio_v13_2.py::test_w13_2_tax_and_cost_summary_breakdown PASSED [ 38%]
tests/test_portfolio_v13_2.py::test_w13_2_api_endpoints PASSED           [ 38%]
tests/test_portfolio_v13_2.py::test_track_a_integrity_w13_2 PASSED       [ 39%]
tests/test_portfolio_v13_3.py::test_w13_3_create_custom_named_accounts PASSED [ 40%]
tests/test_portfolio_v13_3.py::test_w13_3_validation_empty_institution_name PASSED [ 40%]
tests/test_portfolio_v13_3.py::test_track_a_integrity_w13_3 PASSED       [ 41%]
tests/test_portfolio_v13_4.py::test_w13_4_portfolio_health_score_calculated_accurately PASSED [ 42%]
tests/test_portfolio_v13_4.py::test_w13_4_sector_concentration_scoped_to_equity_only PASSED [ 43%]
tests/test_portfolio_v13_4.py::test_track_a_integrity_w13_4 PASSED       [ 43%]
tests/test_portfolio_v13_5.py::test_w13_5_unauthenticated_financial_pages_redirect_to_login PASSED [ 44%]
tests/test_portfolio_v13_5.py::test_w13_5_unauthenticated_api_returns_401_unauthorized PASSED [ 45%]
tests/test_portfolio_v13_5.py::test_w13_5_authenticated_session_isolation PASSED [ 45%]
tests/test_portfolio_v13_5.py::test_track_a_integrity_w13_5 PASSED       [ 46%]
tests/test_ranking.py::test_liquidity_hard_filter PASSED                 [ 47%]
tests/test_ranking.py::test_smart_ranking_weights PASSED                 [ 47%]
tests/test_relative_strength.py::test_relative_strength_calculation PASSED [ 48%]
tests/test_relative_strength.py::test_relative_strength_weak PASSED      [ 49%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_1_all_11_transaction_types PASSED [ 50%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_2_corporate_actions_stock_split PASSED [ 50%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_3_cost_basis_fifo_and_average_with_corporate_action PASSED [ 51%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_4_total_return_calculation PASSED [ 52%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_5_performance_dashboard_multi_period PASSED [ 52%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_6_benchmark_comparison PASSED [ 53%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_1_agent_framework_and_llm_dispatch PASSED [ 54%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_2_portfolio_analyzer_10_metrics PASSED [ 54%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_3_recommendation_engine_buy_hold_sell PASSED [ 55%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_4_report_generator_json_and_pdf PASSED [ 56%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_5_portfolio_advisor_agent_dialog PASSED [ 56%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_6_advisor_web_api_endpoints PASSED [ 57%]
tests/test_wv11_multi_account_import.py::test_w11_1_multi_account_5_types PASSED [ 58%]
tests/test_wv11_multi_account_import.py::test_w11_2_csv_import_preview_and_commit PASSED [ 59%]
tests/test_wv11_multi_account_import.py::test_w11_3_excel_import_preview_and_commit PASSED [ 59%]
tests/test_wv11_multi_account_import.py::test_w11_4_pdf_statement_parser_and_review PASSED [ 60%]
tests/test_wv11_multi_account_import.py::test_w11_5_api_ingestion_framework PASSED [ 61%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_1_legacy_migration_data_integrity PASSED [ 61%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_2_portfolio_v10_pnl_numeric_accuracy PASSED [ 62%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_3_buy_transaction_flow PASSED [ 63%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_4_partial_and_full_sell_flow PASSED [ 63%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_5_cross_feature_data_consistency PASSED [ 64%]
tests/test_wv12_risk_management.py::test_w12_1_var_and_expected_shortfall_calculations PASSED [ 65%]
tests/test_wv12_risk_management.py::test_w12_2_stress_testing_5_macro_and_3_historical_scenarios PASSED [ 65%]
tests/test_wv12_risk_management.py::test_w12_3_drawdown_and_recovery_trajectory PASSED [ 66%]
tests/test_wv12_risk_management.py::test_w12_4_correlation_risk_and_tail_breakdown PASSED [ 67%]
tests/test_wv12_risk_management.py::test_w12_5_risk_factor_attribution_and_concentration_breaches PASSED [ 68%]
tests/test_wv12_risk_management.py::test_w12_6_risk_alerts_and_web_api_endpoints PASSED [ 68%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_account_filtering_and_analyzer_enrichment PASSED [ 69%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_idor_protection_in_endpoints PASSED [ 70%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_agent_context_enrichment_and_quota PASSED [ 70%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_advisor_quota_endpoint PASSED [ 71%]
tests/test_wv15_macro_context.py::test_wv15_1_macro_indicators_database_seeding PASSED [ 72%]
tests/test_wv15_macro_context.py::test_wv15_2_indonesia_macro_context_synthesizer PASSED [ 72%]
tests/test_wv15_macro_context.py::test_wv15_3_api_macro_indonesia_endpoint PASSED [ 73%]
tests/test_wv15_macro_context.py::test_wv15_4_ai_advisor_macro_context_payload_integration PASSED [ 74%]
tests/test_wv18_physical_assets_valuation.py::test_asset_class_enum_has_property_and_vehicle PASSED [ 75%]
tests/test_wv18_physical_assets_valuation.py::test_get_or_create_asset_accepts_property_and_vehicle PASSED [ 75%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_table_has_last_valued_at_column PASSED [ 76%]
tests/test_wv18_physical_assets_valuation.py::test_migration_is_idempotent_on_pre_existing_db_without_column PASSED [ 77%]
tests/test_wv18_physical_assets_valuation.py::test_edit_holding_position_stamps_last_valued_at_for_physical_asset PASSED [ 77%]
tests/test_wv18_physical_assets_valuation.py::test_edit_holding_position_does_not_stamp_valuation_for_equity PASSED [ 78%]
tests/test_wv18_physical_assets_valuation.py::test_mark_holding_valued_returns_fresh_timestamp PASSED [ 79%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_recalculation_preserves_last_valued_at PASSED [ 79%]
tests/test_wv18_physical_assets_valuation.py::test_add_physical_asset_transaction_auto_creates_physical_account PASSED [ 80%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_edit_endpoint_accepts_valuation_notes PASSED [ 81%]
tests/test_wv18_physical_assets_valuation.py::test_physical_asset_classes_constant_matches_new_enum_values PASSED [ 81%]
tests/test_wv18_physical_assets_valuation.py::test_track_a_files_untouched_exist_w18 PASSED [ 82%]
tests/test_wv19_liabilities.py::test_wv19_1_liability_type_enum PASSED   [ 83%]
tests/test_wv19_liabilities.py::test_wv19_2_crud_operations PASSED       [ 84%]
tests/test_wv19_liabilities.py::test_wv19_3_cascade_delete PASSED        [ 84%]
tests/test_wv19_liabilities.py::test_wv19_4_net_worth_integration PASSED [ 85%]
tests/test_wv19_liabilities.py::test_wv19_5_web_api_and_idor PASSED      [ 86%]
tests/test_wv19_liabilities.py::test_track_a_files_untouched_exist_w19 PASSED [ 86%]
tests/test_wv20_future_value_projection.py::test_default_growth_rates PASSED [ 87%]
tests/test_wv20_future_value_projection.py::test_calculate_projected_value PASSED [ 88%]
tests/test_wv20_future_value_projection.py::test_holding_projection_and_custom_rate PASSED [ 88%]
tests/test_wv20_future_value_projection.py::test_non_physical_holding_not_projected PASSED [ 89%]
tests/test_wv20_future_value_projection.py::test_portfolio_net_worth_projection PASSED [ 90%]
tests/test_wv20_future_value_projection.py::test_web_api_endpoints_and_idor PASSED [ 90%]
tests/test_wv21_profile_multiuser.py::test_wv21_1_unauthenticated_api_profile_rejected PASSED [ 91%]
tests/test_wv21_profile_multiuser.py::test_wv21_2_get_user_profile_multiuser_isolation PASSED [ 92%]
tests/test_wv21_profile_multiuser.py::test_wv21_3_update_profile_and_isolation PASSED [ 93%]
tests/test_wv21_profile_multiuser.py::test_wv21_4_email_uniqueness_validation PASSED [ 93%]
tests/test_wv21_profile_multiuser.py::test_wv21_5_idempotent_schema_migration PASSED [ 94%]
tests/test_wv21_profile_multiuser.py::test_track_a_files_untouched_exist_w21 PASSED [ 95%]

================= 144 passed, 1 warning in 112.87s (0:01:52) ==================
```
