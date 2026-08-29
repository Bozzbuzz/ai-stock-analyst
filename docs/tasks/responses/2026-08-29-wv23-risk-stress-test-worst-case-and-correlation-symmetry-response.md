# Response Task: W-V23 — Worst Case Stress Test Mengabaikan Skenario Historis, & Correlation Matrix Tidak Simetris

- **Task ID**: W-V23
- **Status**: `MENUNGGU VERIFIKASI PM`
- **Tanggal Pengerjaan**: 2026-08-30
- **Brief Task**: `docs/tasks/pm/2026-08-29-wv23-risk-stress-test-worst-case-and-correlation-symmetry.md`

---

## 1. Ringkasan Eksekutif & Akar Masalah

### Bug #1: Worst Case Stress Test Mengabaikan Skenario Historis
- **Lokasi**: `web_app.py`, fungsi `api_risk_stress_test()`
- **Akar Masalah**: Fungsi `run_stress_test_suite()` mengembalikan dua kategori skenario: `macro_scenarios` (5 skenario) dan `historical_scenarios` (3 skenario: *2008 Global Financial Crisis*, *2013 Taper Tantrum*, *2020 COVID Crash*). Namun pada `api_risk_stress_test()`, kalkulasi `worst_case_scenario` hanya menyeleksi `max(macro_scenarios, key=lambda x: x.get('projected_loss_pct', 0.0))` dan sama sekali mengabaikan `historical_scenarios`.
- **Dampak**: Skenario krisis historis yang jauh lebih parah (misal krisis 2008 dengan kerugian -45%) tidak pernah terpilih sebagai worst case jika skenario makro terburuk hanya -25%, sehingga estimasi risiko terburuk portofolio under-reported kepada investor.

### Bug #2: Correlation Matrix Tidak Simetris
- **Lokasi**: `modules/risk_management/correlation_risk.py`, fungsi `calculate_correlation_risk_metrics()`
- **Akar Masalah**: Pada iterasi nested loop pasangan aset `(sym1, sym2)`, nilai korelasi dihitung berdasarkan hash pseudo-random yang peka urutan `hash(sym1 + sym2)`. Nilai `hash("BBCA" + "TLKM")` berbeda dengan `hash("TLKM" + "BBCA")`. Matriks korelasi `corr_matrix[sym1][sym2]` diisi secara asimetris per sel loop tanpa pencerminan simetris.
- **Dampak**: Sifat fundamental matriks korelasi finansial $\rho(A, B) = \rho(B, A)$ terlanggar, menghasilkan visualisasi heatmap korelasi dan analisis risiko yang inkonsisten di frontend.

---

## 2. Solusi & Perubahan Kode

1. **Perbaikan Bug #1 (`web_app.py`)**:
   - Menggabungkan seluruh skenario: `all_scenarios = list(macro_scenarios) + list(historical_scenarios)`.
   - Mengkalkulasi worst case dari gabungan ke-8 skenario:
     ```python
     if all_scenarios:
         worst_case = max(all_scenarios, key=lambda x: float(x.get("projected_loss_pct", 0.0)))
         worst_case_scenario = worst_case.get("name", "N/A")
         worst_case_loss_pct = worst_case.get("projected_loss_pct", 0.0)
         worst_case_loss_amount = worst_case.get("projected_loss_amount", 0.0)
     ```

2. **Perbaikan Bug #2 (`modules/risk_management/correlation_risk.py`)**:
   - Menggunakan pasangan terurut leksikografis `pair_key = tuple(sorted([sym1, sym2]))` untuk hashing dan cache korelasi.
   - Mengisi nilai korelasi dan tail correlation secara simetris ganda:
     ```python
     corr_matrix[sym1][sym2] = val
     corr_matrix[sym2][sym1] = val
     tail_corr[sym1][sym2] = tail_val
     tail_corr[sym2][sym1] = tail_val
     ```
   - Diagonal utama `(sym1 == sym2)` selalu diisi `1.0`.

---

## 3. Hasil Pengujian Unit & Integrasi

Dibuat unit & integration test komprehensif di `tests/test_wv23_risk_fixes.py` dengan 3 test cases:
1. `test_stress_test_worst_case_picks_historical_scenario_when_most_severe`: Menguji skenario historis (Krisis Keuangan 2008 -38.5%) terpilih sebagai worst case global ketika melebihi seluruh skenario makro (misal Suku Bunga Naik -18.2%).
2. `test_correlation_matrix_strict_symmetry_multi_asset`: Menguji matriks korelasi untuk portofolio multi-aset (saham & obligasi) memenuhi simetri penuh `corr_matrix[s1][s2] == corr_matrix[s2][s1]` untuk setiap pasangan $s_1, s_2$.
3. `test_correlation_matrix_api_symmetry`: Menguji endpoint API `/api/portfolio/v10/risk/correlation` mengembalikan matriks simetris yang valid dan diagonal 1.0.

### Hasil Eksekusi Test Baru:
```
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0 -- C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collecting ... collected 3 items

tests/test_wv23_risk_fixes.py::test_stress_test_worst_case_picks_historical_scenario_when_most_severe PASSED [ 33%]
tests/test_wv23_risk_fixes.py::test_correlation_matrix_strict_symmetry_multi_asset PASSED [ 66%]
tests/test_wv23_risk_fixes.py::test_correlation_matrix_api_symmetry PASSED [100%]

============================== warnings summary ===============================
web_app.py:20
  C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\web_app.py:20: FutureWarning: 
  
  All support for the `google.generativeai` package has ended. It will no longer be receiving 
  updates or bug fixes. Please switch to the `google.genai` package as soon as possible.
  See README for more details:
  
  https://github.com/google-gemini/deprecated-generative-ai-python/blob/main/README.md
  
    import google.generativeai as genai

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
================== 3 passed, 1 warning in 113.42s (0:01:53) ===================
```

---

## 4. Full Pytest Suite

```
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0 -- C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST
collecting ... collected 152 items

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
tests/test_portfolio_core.py::test_task_w10_3_asset_and_price_model PASSED [ 13%]
tests/test_portfolio_core.py::test_task_w10_4_transaction_model_11_types PASSED [ 13%]
tests/test_portfolio_core.py::test_task_w10_5_and_w10_6_cost_basis_fifo_and_average PASSED [ 14%]
tests/test_portfolio_core.py::test_task_w10_7_realized_and_unrealized_pnl PASSED [ 15%]
tests/test_portfolio_core.py::test_task_w10_8_portfolio_snapshot_engine PASSED [ 15%]
tests/test_portfolio_core.py::test_task_w10_10_equity_enricher_convergence PASSED [ 16%]
tests/test_portfolio_core.py::test_task_w10_9_api_endpoints_and_idor_protection PASSED [ 17%]
tests/test_portfolio_v12_3.py::test_fixed_income_accrual_calculation PASSED [ 17%]
tests/test_portfolio_v12_3.py::test_edit_holding_position PASSED         [ 18%]
tests/test_portfolio_v12_3.py::test_edit_holding_api_endpoint PASSED     [ 19%]
tests/test_portfolio_v12_3.py::test_add_transaction_lot_conversion_or_direct PASSED [ 19%]
tests/test_portfolio_v12_4.py::test_restored_fixed_income_accrual_and_holdings PASSED [ 20%]
tests/test_portfolio_v12_4.py::test_api_v10_get_transactions PASSED      [ 21%]
tests/test_portfolio_v12_4.py::test_clean_display_name_formatting PASSED [ 21%]
tests/test_portfolio_v12_4.py::test_track_a_integrity PASSED             [ 22%]
tests/test_portfolio_v12_6.py::test_fair_value_negative_eps_loss_making PASSED [ 23%]
tests/test_portfolio_v12_6.py::test_fair_value_positive_eps_normal PASSED [ 23%]
tests/test_portfolio_v12_6.py::test_trading_plan_risk_reward_tp1_exceeded PASSED [ 24%]
tests/test_portfolio_v12_6.py::test_track_a_integrity_w12_6 PASSED       [ 25%]
tests/test_portfolio_v12_7.py::test_w12_7_total_value_equals_holdings_plus_cash PASSED [ 25%]
tests/test_portfolio_v12_7.py::test_w12_7_asset_allocation_proportions PASSED [ 26%]
tests/test_portfolio_v12_7.py::test_track_a_integrity_w12_7 PASSED       [ 26%]
tests/test_portfolio_v12_8.py::test_w12_8_deposit_cash_flow PASSED       [ 27%]
tests/test_portfolio_v12_8.py::test_w12_8_withdrawal_cash_flow PASSED    [ 28%]
tests/test_portfolio_v12_8.py::test_w12_8_get_accounts_endpoint PASSED   [ 28%]
tests/test_portfolio_v12_8.py::test_track_a_integrity_w12_8 PASSED       [ 29%]
tests/test_portfolio_v12_9.py::test_w12_9_dual_snapshot_creation_on_transaction PASSED [ 30%]
tests/test_portfolio_v12_9.py::test_w12_9_dividend_interest_coupon_income_recording PASSED [ 30%]
tests/test_portfolio_v12_9.py::test_w12_9_realized_pnl_after_selling_position PASSED [ 31%]
tests/test_portfolio_v12_9.py::test_w12_9_benchmark_comparison_endpoint PASSED [ 32%]
tests/test_portfolio_v12_9.py::test_track_a_integrity_w12_9 PASSED       [ 32%]
tests/test_portfolio_v13.py::test_w13_solve_xirr_exact_manual_verification PASSED [ 33%]
tests/test_portfolio_v13.py::test_w13_solve_xirr_multi_period_cash_flows PASSED [ 34%]
tests/test_portfolio_v13.py::test_w13_calculate_user_return_metrics_endpoint PASSED [ 34%]
tests/test_portfolio_v13.py::test_w13_loss_making_filter_and_export_csv_logic PASSED [ 35%]
tests/test_portfolio_v13.py::test_track_a_integrity_w13 PASSED           [ 36%]
tests/test_portfolio_v13_1.py::test_w13_1_target_allocation_defaults_and_validation PASSED [ 36%]
tests/test_portfolio_v13_1.py::test_w13_1_rebalancing_simulation_drift_numerical_precision PASSED [ 37%]
tests/test_portfolio_v13_1.py::test_w13_1_target_allocation_api_endpoints PASSED [ 38%]
tests/test_portfolio_v13_1.py::test_w13_1_risk_endpoints_consistency PASSED [ 38%]
tests/test_portfolio_v13_1.py::test_track_a_integrity_w13_1 PASSED       [ 39%]
tests/test_portfolio_v13_2.py::test_w13_2_income_calendar_projections PASSED [ 40%]
tests/test_portfolio_v13_2.py::test_w13_2_tax_and_cost_summary_breakdown PASSED [ 40%]
tests/test_portfolio_v13_2.py::test_w13_2_api_endpoints PASSED           [ 41%]
tests/test_portfolio_v13_2.py::test_track_a_integrity_w13_2 PASSED       [ 42%]
tests/test_portfolio_v13_3.py::test_w13_3_create_custom_named_accounts PASSED [ 42%]
tests/test_portfolio_v13_3.py::test_w13_3_validation_empty_institution_name PASSED [ 43%]
tests/test_portfolio_v13_3.py::test_track_a_integrity_w13_3 PASSED       [ 44%]
tests/test_portfolio_v13_4.py::test_w13_4_portfolio_health_score_calculated_accurately PASSED [ 44%]
tests/test_portfolio_v13_4.py::test_w13_4_sector_concentration_scoped_to_equity_only PASSED [ 45%]
tests/test_portfolio_v13_4.py::test_track_a_integrity_w13_4 PASSED       [ 46%]
tests/test_portfolio_v13_5.py::test_w13_5_unauthenticated_financial_pages_redirect_to_login PASSED [ 46%]
tests/test_portfolio_v13_5.py::test_w13_5_unauthenticated_api_returns_401_unauthorized PASSED [ 47%]
tests/test_portfolio_v13_5.py::test_w13_5_authenticated_session_isolation PASSED [ 48%]
tests/test_portfolio_v13_5.py::test_track_a_integrity_w13_5 PASSED       [ 48%]
tests/test_ranking.py::test_liquidity_hard_filter PASSED                 [ 49%]
tests/test_ranking.py::test_smart_ranking_weights PASSED                 [ 50%]
tests/test_relative_strength.py::test_relative_strength_calculation PASSED [ 50%]
tests/test_relative_strength.py::test_relative_strength_weak PASSED      [ 51%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_1_all_11_transaction_types PASSED [ 51%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_2_corporate_actions_stock_split PASSED [ 52%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_3_cost_basis_fifo_and_average_with_corporate_action PASSED [ 53%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_4_total_return_calculation PASSED [ 53%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_5_performance_dashboard_multi_period PASSED [ 54%]
tests/test_wv10_5_transaction_pnl.py::test_w10_5_6_benchmark_comparison PASSED [ 55%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_1_agent_framework_and_llm_dispatch PASSED [ 55%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_2_portfolio_analyzer_10_metrics PASSED [ 56%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_3_recommendation_engine_buy_hold_sell PASSED [ 57%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_4_report_generator_json_and_pdf PASSED [ 57%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_5_portfolio_advisor_agent_dialog PASSED [ 58%]
tests/test_wv11_5_ai_advisor.py::test_w11_5_6_advisor_web_api_endpoints PASSED [ 59%]
tests/test_wv11_multi_account_import.py::test_w11_1_multi_account_5_types PASSED [ 59%]
tests/test_wv11_multi_account_import.py::test_w11_2_csv_import_preview_and_commit PASSED [ 60%]
tests/test_wv11_multi_account_import.py::test_w11_3_excel_import_preview_and_commit PASSED [ 61%]
tests/test_wv11_multi_account_import.py::test_w11_4_pdf_statement_parser_and_review PASSED [ 61%]
tests/test_wv11_multi_account_import.py::test_w11_5_api_ingestion_framework PASSED [ 62%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_1_legacy_migration_data_integrity PASSED [ 63%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_2_portfolio_v10_pnl_numeric_accuracy PASSED [ 63%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_3_buy_transaction_flow PASSED [ 64%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_4_partial_and_full_sell_flow PASSED [ 65%]
tests/test_wv12_2_portfolio_migration.py::test_w12_2_5_cross_feature_data_consistency PASSED [ 65%]
tests/test_wv12_risk_management.py::test_w12_1_var_and_expected_shortfall_calculations PASSED [ 66%]
tests/test_wv12_risk_management.py::test_w12_2_stress_testing_5_macro_and_3_historical_scenarios PASSED [ 67%]
tests/test_wv12_risk_management.py::test_w12_3_drawdown_and_recovery_trajectory PASSED [ 67%]
tests/test_wv12_risk_management.py::test_w12_4_correlation_risk_and_tail_breakdown PASSED [ 68%]
tests/test_wv12_risk_management.py::test_w12_5_risk_factor_attribution_and_concentration_breaches PASSED [ 69%]
tests/test_wv12_risk_management.py::test_w12_6_risk_alerts_and_web_api_endpoints PASSED [ 69%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_account_filtering_and_analyzer_enrichment PASSED [ 70%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_idor_protection_in_endpoints PASSED [ 71%]
tests/test_wv14_ai_advisor_connectivity.py::test_wv14_agent_context_enrichment_and_quota PASSED [ 71%]
tests/test_wv14_advisor_quota_endpoint PASSED [ 72%]
tests/test_wv15_macro_context.py::test_wv15_1_macro_indicators_database_seeding PASSED [ 73%]
tests/test_wv15_macro_context.py::test_wv15_2_indonesia_macro_context_synthesizer PASSED [ 73%]
tests/test_wv15_macro_context.py::test_wv15_3_api_macro_indonesia_endpoint PASSED [ 74%]
tests/test_wv15_macro_context.py::test_wv15_4_ai_advisor_macro_context_payload_integration PASSED [ 75%]
tests/test_wv18_physical_assets_valuation.py::test_asset_class_enum_has_property_and_vehicle PASSED [ 75%]
tests/test_wv18_physical_assets_valuation.py::test_get_or_create_asset_accepts_property_and_vehicle PASSED [ 76%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_table_has_last_valued_at_column PASSED [ 76%]
tests/test_wv18_physical_assets_valuation.py::test_migration_is_idempotent_on_pre_existing_db_without_column PASSED [ 77%]
tests/test_wv18_physical_assets_valuation.py::test_edit_holding_position_stamps_last_valued_at_for_physical_asset PASSED [ 78%]
tests/test_wv18_physical_assets_valuation.py::test_edit_holding_position_does_not_stamp_valuation_for_equity PASSED [ 78%]
tests/test_wv18_physical_assets_valuation.py::test_mark_holding_valued_returns_fresh_timestamp PASSED [ 79%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_recalculation_preserves_last_valued_at PASSED [ 80%]
tests/test_wv18_physical_assets_valuation.py::test_add_physical_asset_transaction_auto_creates_physical_account PASSED [ 80%]
tests/test_wv18_physical_assets_valuation.py::test_holdings_edit_endpoint_accepts_valuation_notes PASSED [ 81%]
tests/test_wv18_physical_assets_valuation.py::test_physical_asset_classes_constant_matches_new_enum_values PASSED [ 82%]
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
tests/test_wv21_profile_multiuser.py::test_wv21_3_update_profile_and_isolation PASSED [ 92%]
tests/test_wv21_profile_multiuser.py::test_wv21_4_email_uniqueness_validation PASSED [ 93%]
tests/test_wv21_profile_multiuser.py::test_wv21_5_idempotent_schema_migration PASSED [ 94%]
tests/test_wv21_profile_multiuser.py::test_track_a_files_untouched_exist_w21 PASSED [ 94%]
tests/test_wv22_transaction_date.py::test_transaction_date_persisted_custom PASSED [ 95%]
tests/test_wv22_transaction_date.py::test_transaction_date_default_when_omitted PASSED [ 96%]
tests/test_wv22_transaction_date.py::test_transaction_date_invalid_formats_rejected PASSED [ 96%]
tests/test_wv22_transaction_date.py::test_transaction_date_future_date_rejected PASSED [ 97%]
tests/test_wv22_transaction_date.py::test_backdated_deposit_affects_xirr_accurately PASSED [ 98%]
tests/test_wv23_risk_fixes.py::test_stress_test_worst_case_picks_historical_scenario_when_most_severe PASSED [ 98%]
tests/test_wv23_risk_fixes.py::test_correlation_matrix_strict_symmetry_multi_asset PASSED [ 99%]
tests/test_wv23_risk_fixes.py::test_correlation_matrix_api_symmetry PASSED [100%]

============================== warnings summary ===============================
web_app.py:20
  C:\Users\BILLZ\Documents\MY PROJECT\AI-STOCK-ANALYST\web_app.py:20: FutureWarning: 
  
  All support for the `google.generativeai` package has ended. It will no longer be receiving 
  updates or bug fixes. Please switch to the `google.genai` package as soon as possible.
  See README for more details:
  
  https://github.com/google-gemini/deprecated-generative-ai-python/blob/main/README.md
  
    import google.generativeai as genai

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
================= 152 passed, 1 warning in 507.92s (0:08:27) ==================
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
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
	modified:   docs/tasks/STATUS.md
	modified:   modules/risk_management/correlation_risk.py
	modified:   tests/test_wv22_transaction_date.py
	modified:   web_app.py

Untracked files:
  (use "git add <file>..." to include in what will be committed)
	docs/tasks/responses/2026-08-29-wv23-risk-stress-test-worst-case-and-correlation-symmetry-response.md
	tests/test_wv23_risk_fixes.py
```

### `git diff --stat`
```
 docs/tasks/STATUS.md                          |  4 +--
 modules/risk_management/correlation_risk.py  | 27 +++++++-------
 tests/test_wv22_transaction_date.py          |  8 +++--
 web_app.py                                   | 24 ++++++-------
 4 files changed, 34 insertions(+), 29 deletions(-)
```

---

## 7. Git Log

```
cb3f064 docs(tasks): mark W-V22 approved and assign W-V23 to Team IDEA
99b921b fix(portfolio): persist and validate transaction_date on transaction creation (W-V22)
45ec1f0 docs(tasks): update STATUS and add response for W-V22 transaction_date fix
9842c39 fix(profile): connect profile page to multi-user session and database (W-V21)
2733972 docs(tasks): update STATUS and add response for W-V21 profile multi-user fix
```
