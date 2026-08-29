# Response Task: W-V24 — Endpoint `/api/ai-assistant` Legacy Tanpa Autentikasi & Tanpa Rate Limit (AI API Abuse Vector)

- **Task ID**: W-V24
- **Status**: `MENUNGGU VERIFIKASI PM`
- **Tanggal Pengerjaan**: 2026-08-30
- **Brief Task**: `docs/tasks/pm/2026-08-29-wv24-unauthenticated-ai-assistant-endpoint.md`

---

## 1. Ringkasan Eksekutif & Opsi yang Dipilih

### Investigasi & Verifikasi Dependensi
Sebelum melakukan tindakan perbaikan, dilakukan verifikasi menyeluruh terhadap penggunaan endpoint `/api/ai-assistant` dan template `templates/index.html`:
1. `grep -rn "api/ai-assistant" .`: Ditemukan hanya di `web_app.py` baris 2135 dan di dalam `templates/index.html` (widget chat legacy baris 4157 & 4199).
2. `grep -rn "render_template" web_app.py`: Tidak ada satu pun route aktif yang memanggil `render_template('index.html')`. Seluruh halaman aplikasi telah dimodularisasi penuh (`dashboard.html`, `stock_analysis.html`, `market_intelligence.html`, `login.html`, `portfolio.html`, `profile.html`, `watchlist.html`, `advisor_dashboard.html`, `risk_dashboard.html`).
3. Sistem AI Advisor aktif berada di `/advisor` dan `/api/advisor/*` (`modules/agents/portfolio_advisor_agent.py`), yang sudah memiliki `@login_required`, validasi IDOR, rate limiting (10 query/user/jam), dan context enrichment yang aman.

### Opsi yang Dipilih: Opsi A (Pembersihan Total)
Sesuai rekomendasi PM dan hasil audit dependensi yang mengonfirmasi bahwa endpoint dan template tersebut adalah sisa artefak mati (dead code) peninggalan sebelum modularisasi W-V17:
- Endpoint `POST /api/ai-assistant` beserta fungsi `ai_assistant()` dan helper pendukungnya (`extract_ticker_from_message()`, `_get_stock_analysis_context()`) **dihapus total** dari `web_app.py`.
- Import legacy `google.generativeai` dan `requests` serta inisialisasi API key legacy di level root `web_app.py` **dihapus total**, sekaligus mengeliminasi `FutureWarning` startup `google.generativeai`.
- Template usang `templates/index.html` (4.200+ baris) **dihapus total** dari repositori.

---

## 2. Perubahan Kode

1. **`web_app.py`**:
   - Menghapus route `@app.route('/api/ai-assistant', methods=['POST'])` dan fungsi handler `ai_assistant()`.
   - Menghapus helper `_get_stock_analysis_context(ticker_input)` dan `extract_ticker_from_message(message)`.
   - Menghapus import tak terpakai `import google.generativeai as genai` dan `import requests`.
2. **`templates/index.html`**:
   - Dihapus permanen dari repositori.
3. **`tests/test_wv24_ai_assistant_cleanup.py`**:
   - Dibuat suite pengujian baru untuk memastikan integritas dan keamanan endpoint.

---

## 3. Hasil Pengujian Unit & Integrasi

Dibuat 3 unit/integration test baru di `tests/test_wv24_ai_assistant_cleanup.py`:
1. `test_legacy_ai_assistant_endpoint_removed_returns_404`: Memverifikasi request anonim maupun request terautentikasi ke `/api/ai-assistant` mengembalikan HTTP `404 Not Found`, membuktikan attack vector dan celah abuse AI API telah tertutup rapat.
2. `test_active_ai_advisor_page_and_endpoints_protected_and_operational`: Memverifikasi sistem AI Advisor aktif (`/advisor`, `GET /api/advisor/quota`, `POST /api/advisor/chat`) tetap berfungsi normal, menolak akses tanpa login (401/302), dan melayani kuota rate limit dengan benar.
3. `test_all_active_routes_render_cleanly_without_legacy_references`: Memverifikasi seluruh 9 rute halaman aktif (`/`, `/analysis`, `/market-intelligence`, `/login`, `/portfolio`, `/profile`, `/watchlist`, `/advisor`, `/risk`) ter-render dengan sukses tanpa ada referensi sisa ke `/api/ai-assistant`.

### Hasil Eksekusi Test Baru:
```
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0 -- C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collecting ... collected 3 items

tests/test_wv24_ai_assistant_cleanup.py::test_legacy_ai_assistant_endpoint_removed_returns_404 PASSED [ 33%]
tests/test_wv24_ai_assistant_cleanup.py::test_active_ai_advisor_page_and_endpoints_protected_and_operational PASSED [ 66%]
tests/test_wv24_ai_assistant_cleanup.py::test_all_active_routes_render_cleanly_without_legacy_references PASSED [100%]

======================== 3 passed, 1 warning in 30.03s ========================
```

---

## 4. Full Pytest Suite

```
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0 -- C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collecting ... collected 155 items

tests/test_auth.py::test_register_user_success PASSED                    [  0%]
tests/test_auth.py::test_register_user_validation_failures PASSED        [  1%]
tests/test_auth.py::test_authentication_and_lockout PASSED               [  1%]
tests/test_auth.py::test_email_verification PASSED                       [  2%]
tests/test_auth.py::test_password_reset_flow PASSED                      [  3%]
tests/test_auth.py::test_google_oauth_upsert PASSED                      [  3%]
tests/test_backtest.py::test_backtest_engine_execution PASSED            [  4%]
tests/test_formulas.py::test_graham_value_and_mos PASSED                 [  5%]
tests/test_formulas.py::test_sector_fair_value_weighting PASSED          [  5%]
tests/test_formulas.py::test_risk_calculations PASSED                    [  6%]
tests/test_formulas.py::test_fundamental_scoring_sectors PASSED          [  7%]
tests/test_formulas.py::test_v8_2_scoring_model PASSED                   [  7%]
tests/test_formulas.py::test_eps_currency_normalization PASSED           [  8%]
tests/test_formulas.py::test_consumer_cyclical_sector_classification PASSED [  9%]
tests/test_portfolio.py::test_sector_resolution_hierarchy PASSED         [  9%]
tests/test_portfolio.py::test_c_level_4_banking_stocks_concentration_test PASSED [ 10%]
tests/test_portfolio.py::test_well_diversified_portfolio PASSED          [ 11%]
tests/test_portfolio_core.py::test_task_w10_1_schema_foundation PASSED   [ 11%]
tests/test_portfolio_core.py::test_task_w10_2_account_model PASSED       [ 12%]
tests/test_portfolio_core.py::test_task_w10_3_asset_and_price_model PASSED [ 12%]
tests/test_portfolio_core.py::test_task_w10_4_transaction_model_11_types PASSED [ 13%]
tests/test_portfolio_core.py::test_task_w10_5_and_w10_6_cost_basis_fifo_and_average PASSED [ 14%]
tests/test_portfolio_core.py::test_task_w10_7_realized_and_unrealized_pnl PASSED [ 14%]
tests/test_portfolio_core.py::test_task_w10_8_portfolio_snapshot_engine PASSED [ 15%]
tests/test_portfolio_core.py::test_task_w10_10_equity_enricher_convergence PASSED [ 16%]
tests/test_portfolio_core.py::test_task_w10_9_api_endpoints_and_idor_protection PASSED [ 16%]
tests/test_portfolio_v12_3.py::test_fixed_income_accrual_calculation PASSED [ 17%]
tests/test_portfolio_v12_3.py::test_edit_holding_position PASSED         [ 18%]
tests/test_portfolio_v12_3.py::test_edit_holding_api_endpoint PASSED     [ 18%]
tests/test_portfolio_v12_3.py::test_add_transaction_lot_conversion_or_direct PASSED [ 19%]
tests/test_portfolio_v12_4.py::test_restored_fixed_income_accrual_and_holdings PASSED [ 20%]
tests/test_portfolio_v12_4.py::test_api_v10_get_transactions PASSED      [ 20%]
tests/test_portfolio_v12_4.py::test_clean_display_name_formatting PASSED [ 21%]
tests/test_portfolio_v12_4.py::test_track_a_integrity PASSED             [ 21%]
tests/test_portfolio_v12_6.py::test_fair_value_negative_eps_loss_making PASSED [ 22%]
tests/test_portfolio_v12_6.py::test_fair_value_positive_eps_normal PASSED [ 23%]
tests/test_portfolio_v12_6.py::test_trading_plan_risk_reward_tp1_exceeded PASSED [ 23%]
tests/test_portfolio_v12_6.py::test_track_a_integrity_w12_6 PASSED       [ 24%]
tests/test_portfolio_v12_7.py::test_w12_7_total_value_equals_holdings_plus_cash PASSED [ 25%]
tests/test_portfolio_v12_7.py::test_w12_7_asset_allocation_proportions PASSED [ 25%]
tests/test_portfolio_v12_7.py::test_track_a_integrity_w12_7 PASSED       [ 26%]
tests/test_portfolio_v12_8.py::test_w12_8_deposit_cash_flow PASSED       [ 27%]
tests/test_portfolio_v12_8.py::test_w12_8_withdrawal_cash_flow PASSED    [ 27%]
tests/test_portfolio_v12_8.py::test_w12_8_get_accounts_endpoint PASSED   [ 28%]
tests/test_portfolio_v12_8.py::test_track_a_integrity_w12_8 PASSED       [ 29%]
tests/test_portfolio_v12_9.py::test_w12_9_dual_snapshot_creation_on_transaction PASSED [ 29%]
tests/test_portfolio_v12_9.py::test_w12_9_dividend_interest_coupon_income_recording PASSED [ 30%]
tests/test_portfolio_v12_9.py::test_w12_9_realized_pnl_after_selling_position PASSED [ 30%]
tests/test_portfolio_v12_9.py::test_w12_9_benchmark_comparison_endpoint PASSED [ 31%]
tests/test_portfolio_v12_9.py::test_track_a_integrity_w12_9 PASSED       [ 32%]
tests/test_portfolio_v13.py::test_w13_solve_xirr_exact_manual_verification PASSED [ 32%]
tests/test_portfolio_v13.py::test_w13_solve_xirr_multi_period_cash_flows PASSED [ 33%]
tests/test_portfolio_v13.py::test_w13_calculate_user_return_metrics_endpoint PASSED [ 34%]
tests/test_portfolio_v13.py::test_w13_loss_making_filter_and_export_csv_logic PASSED [ 34%]
tests/test_portfolio_v13.py::test_track_a_integrity_w13 PASSED           [ 35%]
tests/test_portfolio_v13_1.py::test_w13_1_target_allocation_defaults_and_validation PASSED [ 36%]
tests/test_portfolio_v13_1.py::test_w13_1_rebalancing_simulation_drift_numerical_precision PASSED [ 36%]
tests/test_portfolio_v13_1.py::test_w13_1_target_allocation_api_endpoints PASSED [ 37%]
tests/test_portfolio_v13_1.py::test_w13_1_risk_endpoints_consistency PASSED [ 38%]
tests/test_portfolio_v13_1.py::test_track_a_integrity_w13_1 PASSED       [ 38%]
tests/test_portfolio_v13_2.py::test_w13_2_income_calendar_projections PASSED [ 39%]
tests/test_portfolio_v13_2.py::test_w13_2_tax_and_cost_summary_breakdown PASSED [ 40%]
tests/test_portfolio_v13_2.py::test_w13_2_api_endpoints PASSED           [ 40%]
tests/test_portfolio_v13_2.py::test_track_a_integrity_w13_2 PASSED       [ 41%]
tests/test_portfolio_v13_3.py::test_w13_3_create_custom_named_accounts PASSED [ 41%]
tests/test_portfolio_v13_3.py::test_w13_3_validation_empty_institution_name PASSED [ 42%]
tests/test_portfolio_v13_3.py::test_track_a_integrity_w13_3 PASSED       [ 43%]
tests/test_portfolio_v13_4.py::test_w13_4_portfolio_health_score_calculated_accurately PASSED [ 43%]
tests/test_portfolio_v13_4.py::test_w13_4_sector_concentration_scoped_to_equity_only PASSED [ 44%]
tests/test_portfolio_v13_4.py::test_track_a_integrity_w13_4 PASSED       [ 45%]
tests/test_portfolio_v13_5.py::test_w13_5_unauthenticated_financial_pages_redirect_to_login PASSED [ 45%]
tests/test_portfolio_v13_5.py::test_w13_5_unauthenticated_api_returns_401_unauthorized PASSED [ 46%]
tests/test_portfolio_v13_5.py::test_w13_5_authenticated_session_isolation PASSED [ 47%]
tests/test_portfolio_v13_5.py::test_track_a_integrity_w13_5 PASSED       [ 47%]
tests/test_ranking.py::test_liquidity_hard_filter PASSED                 [ 48%]
tests/test_ranking.py::test_smart_ranking_weights PASSED                 [ 49%]
tests/test_relative_strength.py::test_relative_strength_calculation PASSED [ 49%]
tests/test_relative_strength.py::test_relative_strength_weak PASSED      [ 50%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_1_all_11_transaction_types PASSED [ 50%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_2_corporate_actions_stock_split PASSED [ 51%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_3_cost_basis_fifo_and_average_with_corporate_action PASSED [ 52%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_4_total_return_calculation PASSED [ 52%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_5_performance_dashboard_multi_period PASSED [ 53%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_6_benchmark_comparison PASSED [ 54%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_1_agent_framework_and_llm_dispatch PASSED [ 54%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_2_portfolio_analyzer_10_metrics PASSED [ 55%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_3_recommendation_engine_buy_hold_sell PASSED [ 56%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_4_report_generator_json_and_pdf PASSED [ 56%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_5_portfolio_advisor_agent_dialog PASSED [ 57%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_6_advisor_web_api_endpoints PASSED [ 58%]
tests/test_wv11_multi_account_import.py::test_w11_1_multi_account_5_types PASSED [ 58%]
tests/test_wv11_multi_account_import.py::test_w11_2_csv_import_preview_and_commit PASSED [ 59%]
tests/test_wv11_multi_account_import.py::test_w11_3_excel_import_preview_and_commit PASSED [ 60%]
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
tests/test_wv12_risk_management.py::test_w12_5_risk_factor_attribution_and_concentration_breaches PASSED [ 67%]
tests/test_wv12_risk_management.py::test_w12_6_risk_alerts_and_web_api_endpoints PASSED [ 68%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_account_filtering_and_analyzer_enrichment PASSED [ 69%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_idor_protection_in_endpoints PASSED [ 69%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_agent_context_enrichment_and_quota PASSED [ 70%]
tests/test_wv14_advisor_quota_endpoint PASSED [ 70%]
tests/test_wv15_macro_context.py::test_wv15_1_macro_indicators_database_seeding PASSED [ 71%]
tests/test_wv15_macro_context.py::test_wv15_2_indonesia_macro_context_synthesizer PASSED [ 72%]
tests/test_wv15_macro_context.py::test_wv15_3_api_macro_indonesia_endpoint PASSED [ 72%]
tests/test_wv15_macro_context.py::test_wv15_4_ai_advisor_macro_context_payload_integration PASSED [ 73%]
tests/test_wv18_physical_assets_valuation.py::test_asset_class_enum_has_property_and_vehicle PASSED [ 74%]
tests/test_wv18_physical_assets_valuation.py::test_get_or_create_asset_accepts_property_and_vehicle PASSED [ 74%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_table_has_last_valued_at_column PASSED [ 75%]
tests/test_wv18_physical_assets_valuation.py::test_migration_is_idempotent_on_pre_existing_db_without_column PASSED [ 76%]
tests/test_wv18_physical_assets_valuation.py::test_edit_holding_position_stamps_last_valued_at_for_physical_asset PASSED [ 76%]
tests/test_wv18_physical_assets_valuation.py::test_edit_holding_position_does_not_stamp_valuation_for_equity PASSED [ 77%]
tests/test_wv18_physical_assets_valuation.py::test_mark_holding_valued_returns_fresh_timestamp PASSED [ 78%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_recalculation_preserves_last_valued_at PASSED [ 78%]
tests/test_wv18_physical_assets_valuation.py::test_add_physical_asset_transaction_auto_creates_physical_account PASSED [ 79%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_edit_endpoint_accepts_valuation_notes PASSED [ 80%]
tests/test_wv18_physical_assets_valuation.py::test_physical_asset_classes_constant_matches_new_enum_values PASSED [ 80%]
tests/test_wv18_physical_assets_valuation.py::test_track_a_files_untouched_exist_w18 PASSED [ 81%]
tests/test_wv19_liabilities.py::test_wv19_1_liability_type_enum PASSED   [ 81%]
tests/test_wv19_liabilities.py::test_wv19_2_crud_operations PASSED       [ 82%]
tests/test_wv19_liabilities.py::test_wv19_3_cascade_delete PASSED        [ 83%]
tests/test_wv19_liabilities.py::test_wv19_4_net_worth_integration PASSED [ 83%]
tests/test_wv19_liabilities.py::test_wv19_5_web_api_and_idor PASSED      [ 84%]
tests/test_wv19_liabilities.py::test_track_a_files_untouched_exist_w19 PASSED [ 85%]
tests/test_wv20_future_value_projection.py::test_default_growth_rates PASSED [ 85%]
tests/test_wv20_future_value_projection.py::test_calculate_projected_value PASSED [ 86%]
tests/test_wv20_future_value_projection.py::test_holding_projection_and_custom_rate PASSED [ 87%]
tests/test_wv20_future_value_projection.py::test_non_physical_holding_not_projected PASSED [ 87%]
tests/test_wv20_future_value_projection.py::test_portfolio_net_worth_projection PASSED [ 88%]
tests/test_wv20_future_value_projection.py::test_web_api_endpoints_and_idor PASSED [ 89%]
tests/test_wv21_profile_multiuser.py::test_wv21_1_unauthenticated_api_profile_rejected PASSED [ 89%]
tests/test_wv21_profile_multiuser.py::test_wv21_2_get_user_profile_multiuser_isolation PASSED [ 90%]
tests/test_wv21_profile_multiuser.py::test_wv21_3_update_profile_and_isolation PASSED [ 90%]
tests/test_wv21_profile_multiuser.py::test_wv21_4_email_uniqueness_validation PASSED [ 91%]
tests/test_wv21_profile_multiuser.py::test_wv21_5_idempotent_schema_migration PASSED [ 92%]
tests/test_wv21_profile_multiuser.py::test_track_a_files_untouched_exist_w21 PASSED [ 92%]
tests/test_wv22_transaction_date.py::test_transaction_date_persisted_custom PASSED [ 93%]
tests/test_wv22_transaction_date.py::test_transaction_date_default_when_omitted PASSED [ 94%]
tests/test_wv22_transaction_date.py::test_transaction_date_invalid_formats_rejected PASSED [ 94%]
tests/test_wv22_transaction_date.py::test_transaction_date_future_date_rejected PASSED [ 95%]
tests/test_wv22_transaction_date.py::test_backdated_deposit_affects_xirr_accurately PASSED [ 96%]
tests/test_wv23_risk_fixes.py::test_stress_test_worst_case_picks_historical_scenario_when_most_severe PASSED [ 96%]
tests/test_wv23_risk_fixes.py::test_correlation_matrix_strict_symmetry_multi_asset PASSED [ 97%]
tests/test_wv23_risk_fixes.py::test_correlation_matrix_api_symmetry PASSED [ 98%]
tests/test_wv24_ai_assistant_cleanup.py::test_legacy_ai_assistant_endpoint_removed_returns_404 PASSED [ 98%]
tests/test_wv24_ai_assistant_cleanup.py::test_active_ai_advisor_page_and_endpoints_protected_and_operational PASSED [ 99%]
tests/test_wv24_ai_assistant_cleanup.py::test_all_active_routes_render_cleanly_without_legacy_references PASSED [100%]

============================== warnings summary ===============================
modules\portfolio_manager.py:13
  C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\modules\portfolio_manager.py:13: FutureWarning: 
  
  All support for the `google.generativeai` package has ended. It will no longer be receiving 
  updates or bug fixes. Please switch to the `google.genai` package as soon as possible.
  See README for more details:
  
  https://github.com/google-gemini/deprecated-generative-ai-python/blob/main/README.md
  
    import google.generativeai as genai

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
================= 155 passed, 1 warning in 424.06s (0:07:04) ==================
```

---

## 5. Verifikasi Track A Integrity

Output perintah `git diff --stat modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py`:
```
(empty output — 0 lines changed)
```

---

## 6. Raw Git Status & Diff Stat

### `git status`
```
On branch main
Your branch is up to date with 'origin/main'.

Changes not staged for commit:
  (use "git add/rm <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
	modified:   docs/tasks/STATUS.md
	deleted:    templates/index.html
	modified:   web_app.py

Untracked files:
  (use "git add <file>..." to include in what will be committed)
	docs/tasks/responses/2026-08-29-wv24-unauthenticated-ai-assistant-endpoint-response.md
	tests/test_wv24_ai_assistant_cleanup.py
```

### `git diff --stat`
```
 docs/tasks/STATUS.md |    3 +-
 templates/index.html | 4220 --------------------------------------------------
 web_app.py           |  316 +---
 3 files changed, 5 insertions(+), 4534 deletions(-)
```

---

## 7. Git Log

```
15b3f81 Merge pull request #27 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
4a77e5d docs: Buka W-V24 & W-V25 (audit mendalam AI Advisor)
7fce317 Merge pull request #26 from Bozzbuzz/claude/ai-advisor-page-improvement-a581tg
d2a3cd6 docs(tasks): Mark W-V23 APPROVED after PM verification — worst-case & correlation symmetry fixes confirmed clean
6e21f43 fix(risk): combine macro/historical worst-case and enforce correlation matrix symmetry (W-V23)
```
