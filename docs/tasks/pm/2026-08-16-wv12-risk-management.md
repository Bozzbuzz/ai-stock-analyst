# Task: W-V12 — Risk Management & Portfolio Stress Testing

Status: `TODO`
Ditulis: 2026-08-16
Prasyarat: W-V11.5 AI Portfolio Advisor — `APPROVED` (diverifikasi independen 2026-08-16)

## Sebelum Mulai — Aturan Wajib

- **Satu commit = satu topik.** Jangan `git add -A`/`git add .`. Staging harus selektif per file.
- Mulai dari kondisi `main` saat ini (HEAD `21cfd38` atau setelahnya, tanpa perubahan pada file Track A).
- Jangan sentuh `modules/scoring.py`/`risk.py`/`recommendation.py`/`market_regime.py` di task ini.
- Pastikan `git status` menunjukkan hanya file baru/yang dimodifikasi di folder `modules/risk_management/`, `tests/` — bukan file runtime cache/logs/db.
- Semua perhitungan harus menggunakan data historis portfolio (dari W-V11 snapshots + transactions), bukan simulasi random yang arbitrary.

## Tujuan Fase Ini

Implementasi sistem manajemen risiko komprehensif untuk portofolio multi-aset: Value at Risk (VaR), Expected Shortfall, stress testing under various market regimes, drawdown analysis, correlation risk detection, dan tail-risk metrics. Memberikan user visibility penuh terhadap downside exposure dan portfolio resilience dalam kondisi pasar ekstrem.

## Task Breakdown

### W12-1 — Value at Risk (VaR) & Expected Shortfall Engine
File: `modules/risk_management/var_engine.py`
- Hitung Historical VaR (95%, 99% confidence level) berdasarkan return historis portfolio dari last 1/5/10 years.
- Hitung Expected Shortfall (ES) / Conditional VaR: rata-rata loss melebihi VaR threshold.
- Breakdown VaR per aset class: equities, crypto, bonds, cash (marginal contribution to portfolio VaR).
- Untuk backtest: gunakan portfolio_snapshots + transaction history; jangan generate synthetic return.
- Kriteria selesai: untuk portfolio test case dengan 5 tahun historis, VaR 95% dan ES hasil perhitungan bisa diverifikasi manual (cross-check dengan spreadsheet historical return simple).

### W12-2 — Stress Scenario Engine
File: `modules/risk_management/stress_scenarios.py`
- Definisikan 5 macro stress scenarios: (1) Market Crash (-30% IDX), (2) Liquidity Crisis (-20% all), (3) Inflation Spike (bonds -15%, equities +5%), (4) Geopolitical Event (-25% IDX + crypto), (5) Interest Rate Shock (bonds -20%).
- Untuk setiap scenario, simulasikan portfolio loss menggunakan asset correlation matrix (bukan independent).
- Tampilkan worst-case loss per asset class dan aggregate portfolio loss per scenario.
- **Wajib include historical scenario backtest**: ambil 3 historis event nyata (2020 COVID crash, 2022 tech selloff, 2023 banking crisis), compute actual portfolio loss jika punya holdings saat itu.
- Kriteria selesai: 5 macro scenarios + 3 historical scenario yield numeric loss estimates yang masuk akal (tidak volatility explosion 100x).

### W12-3 — Drawdown & Recovery Analysis
File: `modules/risk_management/drawdown_analysis.py`
- Hitung Maximum Drawdown (from peak to trough) per periode (1Y, 5Y, Since Inception).
- Hitung duration of drawdown (berapa lama recovery ke previous peak).
- Breakdown drawdown source: which asset class contributed most to drawdown.
- **Wajib hitung forward-looking recovery time**: jika current position in drawdown, estimate how long to recover at historical average return rate.
- Kriteria selesai: untuk portfolio dengan historical return data, compute max drawdown, duration, dan recovery time yang konsisten.

### W12-4 — Correlation Risk & Tail Risk
File: `modules/risk_management/correlation_risk.py`
- Hitung rolling correlation matrix (30-day window) antar major holdings dan across asset classes.
- Flag **correlation breakdown**: saat bearish market, correlation naik drastis (semua jatuh bareng), diversification benefit hilang.
- Hitung tail dependence: berapa % dari portfolio pairwise correlations menjadi >0.8 saat market down 10%+.
- Implement copula-based tail risk assessment (Gaussian copula, atau simple approach via quantile correlation).
- Kriteria selesai: correlation matrix dan tail risk metrics tersaji clear dalam JSON/dashboard, dengan interpretasi untuk user.

### W12-5 — Risk Factor Attribution
File: `modules/risk_management/risk_attribution.py`
- Breakdown portfolio risk berdasarkan risk factors: (1) Equity Beta, (2) Sector Concentration, (3) Single-Stock Concentration, (4) Liquidity Risk (illiquid asset %), (5) Geopolitical Risk.
- Untuk setiap risk factor, estimasi contribution ke total portfolio volatility.
- Flag over-concentration risk: single asset >15%, sector >25%, illiquid assets >10%.
- Kriteria selesai: risk attribution report menunjukkan top 3-5 risk factors dan magnitude kontribusi numerik.

### W12-6 — Risk Dashboard & Alert System
File: `templates/risk_dashboard.html`, `modules/risk_management/alerts.py`
- Dashboard web menampilkan: VaR/ES gauge, Drawdown timeline, Top risk scenarios + losses, Correlation heatmap, Risk factor breakdown.
- Alert system: trigger warning jika VaR exceeds threshold, drawdown >20%, correlation spike, concentration breach.
- Alert preferences: user bisa setting threshold & notification channel (on-page, email, Slack — future).
- Kriteria selesai: dashboard load dan render mock portfolio data tanpa crash, alert logic berfungsi.

## Data Flow Integration

```
Portfolio Data (W-V11 accounts + snapshots)
    ↓
Historical Returns
    ↓
W12-1 VaR/ES Engine
    ↓ Outputs: VaR 95/99%, ES, marginal contribution
    ↓
W12-2 Stress Scenarios
    ↓ Inputs: asset correlations, macro scenario deltas
    ↓ Outputs: stress loss per scenario
    ↓
W12-3 Drawdown Analysis
    ↓ Inputs: portfolio value history
    ↓ Outputs: max DD, recovery time
    ↓
W12-4 Correlation Risk
    ↓ Inputs: rolling return correlation matrix
    ↓ Outputs: tail dependence, correlation breakdown flag
    ↓
W12-5 Risk Attribution
    ↓ Inputs: holding weights, factor exposures
    ↓ Outputs: risk factor contribution
    ↓
W12-6 Risk Dashboard
    ↓ Renders all metrics + alerts
```

**WAJIB**: Tidak mengubah Track A data (Fair Value, Technical, Market Regime) — risk analysis only reads & aggregates existing data.

## Definition of Done — Fase W-V12

- [ ] VaR & Expected Shortfall engine output metrics terverifikasi manual
- [ ] 5 macro stress scenarios + 3 historical scenarios tested, loss estimates masuk akal
- [ ] Drawdown analysis hitung max DD, duration, recovery time
- [ ] Correlation risk & tail dependence metrics tersaji
- [ ] Risk attribution breakdown menunjukkan top risk factors
- [ ] Risk dashboard web berfungsi, alert logic trigger sesuai threshold
- [ ] `modules/scoring.py`, `risk.py`, `recommendation.py`, `market_regime.py` — **tidak berubah** (verifikasi dengan `git diff 21cfd38..HEAD -- modules/scoring.py modules/risk.py modules/recommendation.py modules/market_regime.py` harus kosong)
- [ ] `git status` bersih di `main` (hanya file baru/diubah di modules/risk_management/, templates/, tests/)
- [ ] `pytest tests/ -v` semua pass (minimal 6 test untuk W-V12, focused pada VaR/stress/drawdown/correlation/attribution/dashboard)
- [ ] Response ditulis di `docs/tasks/responses/2026-08-16-wv12-risk-management-response.md` mengikuti format `docs/tasks/responses/README.md`, sertakan output mentah git log/status/diff --stat/pytest -v

## Notes & Constraints

1. **Historical Data**: Semua perhitungan risk harus based on actual historical portfolio data (tidak synthetic). Jika portfolio baru (<1 tahun), gunakan sector/market data proxy untuk risk estimation.
2. **Correlation Matrix**: Use pandas rolling correlation atau numpy.corrcoef. For tail risk, dapat menggunakan quantile-based approach (simple) atau copula (advanced).
3. **Stress Scenario Calibration**: Macro scenario deltas harus based on historical crisis analogs (2020 COVID, 2022 war/inflation, 2008 GFC). Jangan arbitrary shock values.
4. **VaR Limitations**: Dokumentasikan bahwa VaR assumes distribution tail stability (may underestimate tail risk). Selalu disertai dengan Expected Shortfall.
5. **Backward Compatibility**: Risk analysis adalah layer atas Track A+B — jangan ubah scoring, risk, recommendation, market_regime yang sudah approved.
