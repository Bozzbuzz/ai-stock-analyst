def generate_explanation(ticker, company_name, recommendation, technical=None, risk=None, fair_value=None, fundamental=None, market=None, support_resistance=None):
    """
    Generates structured AI explanation for Scalping, Swing Trading, and Value Investing.
    Handles both object parameters and fallback positional values.
    """
    comp = company_name if company_name else ticker

    # Backward compatibility check for legacy positional arguments:
    # (ticker, company_name, recommendation, trend, market_regime, mos, rr_ratio)
    if isinstance(technical, str):
        legacy_trend = technical
        legacy_market_regime = risk if isinstance(risk, str) else "NETRAL"
        legacy_mos = fair_value if isinstance(fair_value, (int, float)) else 0
        legacy_rr_ratio = fundamental if isinstance(fundamental, (int, float)) else 1.0
        
        technical = {"trend": legacy_trend, "rsi": 50, "price": 0, "volume": 0, "volume_ma20": 0}
        risk = {"buy_low": 0, "buy_high": 0, "stop_loss": 0, "tp1": 0, "rr_ratio": legacy_rr_ratio}
        fair_value = {"margin_of_safety": legacy_mos, "intrinsic_value": 0, "valuation_status": "FAIR"}
        fundamental = {"roe": None, "per": None}
        market = {"market_regime": legacy_market_regime}

    # Normalize technical
    tech_trend = getattr(technical, 'trend', 'SIDEWAYS') if hasattr(technical, 'trend') else (technical.get('trend', 'SIDEWAYS') if isinstance(technical, dict) else 'SIDEWAYS')
    rsi = getattr(technical, 'rsi', 50) if hasattr(technical, 'rsi') else (technical.get('rsi', 50) if isinstance(technical, dict) else 50)
    price = getattr(technical, 'price', 0) if hasattr(technical, 'price') else (technical.get('price', 0) if isinstance(technical, dict) else 0)
    vol = getattr(technical, 'volume', 0) if hasattr(technical, 'volume') else (technical.get('volume', 0) if isinstance(technical, dict) else 0)
    vol_ma = getattr(technical, 'volume_ma20', 0) if hasattr(technical, 'volume_ma20') else (technical.get('volume_ma20', 0) if isinstance(technical, dict) else 0)

    # Normalize risk
    buy_low = getattr(risk, 'buy_low', price * 0.98) if hasattr(risk, 'buy_low') else (risk.get('buy_low', price * 0.98) if isinstance(risk, dict) else price * 0.98)
    buy_high = getattr(risk, 'buy_high', price * 1.01) if hasattr(risk, 'buy_high') else (risk.get('buy_high', price * 1.01) if isinstance(risk, dict) else price * 1.01)
    stop_loss = getattr(risk, 'stop_loss', price * 0.95) if hasattr(risk, 'stop_loss') else (risk.get('stop_loss', price * 0.95) if isinstance(risk, dict) else price * 0.95)
    tp1 = getattr(risk, 'tp1', price * 1.05) if hasattr(risk, 'tp1') else (risk.get('tp1', price * 1.05) if isinstance(risk, dict) else price * 1.05)
    rr_ratio = getattr(risk, 'rr_ratio', 1.0) if hasattr(risk, 'rr_ratio') else (risk.get('rr_ratio', 1.0) if isinstance(risk, dict) else 1.0)

    # Normalize fair_value
    mos = getattr(fair_value, 'margin_of_safety', 0) if hasattr(fair_value, 'margin_of_safety') else (fair_value.get('margin_of_safety', 0) if isinstance(fair_value, dict) else 0)
    intrinsic_val = getattr(fair_value, 'intrinsic_value', 0) if hasattr(fair_value, 'intrinsic_value') else (fair_value.get('intrinsic_value', 0) if isinstance(fair_value, dict) else 0)
    val_status = getattr(fair_value, 'valuation_status', 'FAIR') if hasattr(fair_value, 'valuation_status') else (fair_value.get('valuation_status', 'FAIR') if isinstance(fair_value, dict) else 'FAIR')

    # Normalize fundamental
    roe = getattr(fundamental, 'roe', None) if hasattr(fundamental, 'roe') else (fundamental.get('roe', None) if isinstance(fundamental, dict) else None)
    per = getattr(fundamental, 'per', None) if hasattr(fundamental, 'per') else (fundamental.get('per', None) if isinstance(fundamental, dict) else None)
    eps = getattr(fundamental, 'eps', None) if hasattr(fundamental, 'eps') else (fundamental.get('eps', fundamental.get('trailingEps', None)) if isinstance(fundamental, dict) else None)

    # W-V37: Disable valuation/accumulate narasi for negative EPS (loss-making companies)
    if eps is not None and eps < 0:
        return {
            "summary": f"{comp} ({ticker}) saat ini mencatatkan EPS negatif ({eps:.2f}). Perusahaan belum profitable, sehingga valuasi wajar dan narasi akumulasi dinonaktifkan. Rekomendasi: AVOID — tunggu hingga perusahaan kembali mencetak laba.",
            "scalping": "Tidak disarankan untuk posisi agresif karena fundamental sedang rugi.",
            "swing": "AVOID. Tunggu konfirmasi perbaikan kinerja laba sebelum masuk.",
            "value_investing": "Tidak dapat divaluasi (rugi). Tunggu hingga perusahaan kembali profitable sebelum mempertimbangkan akumulasi.",
        }

    # Normalize market
    market_regime = getattr(market, 'market_regime', 'NETRAL') if hasattr(market, 'market_regime') else (market.get('market_regime', 'NETRAL') if isinstance(market, dict) else 'NETRAL')

    # Normalize support & resistance
    s1 = support_resistance.get('support_1', price * 0.97) if isinstance(support_resistance, dict) else price * 0.97
    r1 = support_resistance.get('resistance_1', price * 1.03) if isinstance(support_resistance, dict) else price * 1.03

    # ==================== 1. SCALPING ====================
    vol_spike = (vol > vol_ma * 1.2) if (vol and vol_ma) else False
    
    if rsi > 55 and tech_trend in ["BULLISH", "RECOVERY"]:
        scalp_signal = "BUY / MOMENTUM"
        scalp_type = "bullish"
        scalp_momentum = "BULLISH / IMPULSIF"
        scalp_mom_color = "text-emerald-400"
    elif tech_trend == "BEARISH" or rsi > 70:
        scalp_signal = "AVOID / HIGH RISK"
        scalp_type = "bearish"
        scalp_momentum = "OVERBOUGHT / WEAK"
        scalp_mom_color = "text-red-400"
    else:
        scalp_signal = "NEUTRAL / WAIT"
        scalp_type = "neutral"
        scalp_momentum = "KONSOLIDASI (Netral)"
        scalp_mom_color = "text-amber-400"

    scalp_tp = price * 1.02 if price else tp1
    scalp_sl = price * 0.985 if price else stop_loss
    tp_pct = ((scalp_tp - price) / price * 100) if price else 2.0
    sl_pct = ((price - scalp_sl) / price * 100) if price else 1.5

    scalp_bullets = []
    if scalp_type == "bullish":
        scalp_bullets.append(f"Momentum intraday **POSITIF** didorong indikator RSI di level **{rsi:.1f}** dan tren bullish.")
        scalp_bullets.append(f"Volume transaksi terpantau {'**SPIKE DI ATAS RATA-RATA**' if vol_spike else '**STABIL**'}, mendukung kelanjutan impulsif.")
        scalp_bullets.append(f"Area ideal **ENTRY** cepat pada kisaran **Rp {int(buy_low):,} - Rp {int(buy_high):,}**.")
        scalp_bullets.append(f"Target **TAKE PROFIT** cepat di **Rp {int(scalp_tp):,} (+{tp_pct:.1f}%)** dan **STOP LOSS** di **Rp {int(scalp_sl):,} (-{sl_pct:.1f}%)**.")
    elif scalp_type == "bearish":
        scalp_bullets.append(f"Momentum intraday tergolong **LEMAH / RISIKAN** dengan tren **{tech_trend}**.")
        scalp_bullets.append("Orderbook & volume belum menunjukkan akumulasi agresif dari buyer.")
        scalp_bullets.append("Disarankan **WAIT & SEE** hingga ada lonjakan volume dan perbaikan momentum intraday.")
        scalp_bullets.append(f"Jika masuk, disiplin batasi batas rugi dengan Stop Loss di **Rp {int(scalp_sl):,}**.")
    else:
        scalp_bullets.append(f"Pergerakan harga saat ini **SIDEWAYS / KONSOLIDASI** dengan RSI di **{rsi:.1f}**.")
        scalp_bullets.append("Volume transaksi relatif normal tanpa lonjakan signifikan yang menandai fenomena breakout.")
        scalp_bullets.append(f"Disarankan **WAIT** sampai harga menembus batas resisten intraday **Rp {int(r1):,}**.")
        scalp_bullets.append(f"Disiplin pasang Stop Loss cepat di area **Rp {int(scalp_sl):,}** jika terjadi false breakout.")

    scalping_data = {
        "signal": scalp_signal,
        "signal_type": scalp_type,
        "metrics": [
            { "label": "Momentum", "value": scalp_momentum, "color": scalp_mom_color },
            { "label": "Area Entry", "value": f"Rp {int(buy_low):,} - {int(buy_high):,}", "color": "text-slate-200" },
            { "label": "Stop Loss", "value": f"Rp {int(scalp_sl):,} (-{sl_pct:.1f}%)", "color": "text-red-400" },
            { "label": "Target Profit", "value": f"Rp {int(scalp_tp):,} (+{tp_pct:.1f}%)", "color": "text-emerald-400" }
        ],
        "bullets": scalp_bullets
    }

    # ==================== 2. SWING TRADING ====================
    if recommendation in ["STRONG BUY", "BUY"] and rr_ratio >= 1.5:
        swing_signal = f"{recommendation} / SWING"
        swing_type = "bullish"
    elif recommendation in ["AVOID", "SELL"] or rr_ratio < 1.0:
        swing_signal = f"{recommendation} / WAIT"
        swing_type = "bearish"
    else:
        swing_signal = "ACCUMULATE / WAIT"
        swing_type = "neutral"

    rr_status_str = f"1:{rr_ratio:.1f} ({'Sangat Baik' if rr_ratio >= 2 else 'Cukup Baik' if rr_ratio >= 1.2 else 'Kurang Ideal'})"
    rr_color = "text-emerald-400" if rr_ratio >= 1.5 else "text-amber-400" if rr_ratio >= 1.0 else "text-red-400"

    swing_bullets = []
    swing_bullets.append(f"Tren teknikal harian berada dalam status **{tech_trend}** dengan RSI **{rsi:.1f}**.")
    if swing_type == "bullish":
        swing_bullets.append(f"Pola chart menunjukkan akumulasi sehat di sekitar area Key Support **Rp {int(s1):,}**.")
        swing_bullets.append(f"Rasio Risk/Reward sangat menguntungkan (**1:{rr_ratio:.1f}**), menawarkan rasio potensi profit terhadap risiko yang terukur.")
        swing_bullets.append(f"Target swing utama menguji Key Resistance **Rp {int(r1):,}** dengan batas Stop Loss di **Rp {int(stop_loss):,}**.")
    elif swing_type == "bearish":
        swing_bullets.append(f"Harga tertahan tren **{tech_trend}** atau rasio Risk/Reward (**1:{rr_ratio:.1f}**) tergolong kurang proporsional.")
        swing_bullets.append(f"Kondisi pasar IHSG saat ini **{market_regime}**, meningkatkan risiko tekanan jual dari resisten.")
        swing_bullets.append(f"Tunggu konfirmasi sinyal reversal atau *buy on pullback* mendekati Support **Rp {int(s1):,}**.")
        swing_bullets.append(f"Batas proteksi kerugian (Stop Loss) dapat ditempatkan di level **Rp {int(stop_loss):,}**.")
    else:
        swing_bullets.append(f"Saham bergerak konsolidasi dalam kisaran Support **Rp {int(s1):,}** dan Resistance **Rp {int(r1):,}**.")
        swing_bullets.append(f"Kondisi pasar makro **{market_regime}**, disarankan aksi akumulasi bertahap.")
        swing_bullets.append(f"Area akumulasi optimal di kisaran **Rp {int(buy_low):,} - Rp {int(buy_high):,}**.")
        swing_bullets.append(f"Batas penutupan posisi (Stop Loss) disiapkan di level **Rp {int(stop_loss):,}**.")

    swing_data = {
        "signal": swing_signal,
        "signal_type": swing_type,
        "metrics": [
            { "label": "Trend Harian", "value": tech_trend, "color": "text-emerald-400" if tech_trend=="BULLISH" else "text-amber-400" if tech_trend in ["SIDEWAYS","RECOVERY"] else "text-red-400" },
            { "label": "Key Support", "value": f"Rp {int(s1):,}", "color": "text-emerald-400" },
            { "label": "Key Resistance", "value": f"Rp {int(r1):,}", "color": "text-red-400" },
            { "label": "Risk/Reward", "value": rr_status_str, "color": rr_color }
        ],
        "bullets": swing_bullets
    }

    # ==================== 3. VALUE INVESTING ====================
    if mos is not None and mos > 15:
        value_signal = "BUY / UNDERVALUED"
        value_type = "bullish"
        val_color = "text-emerald-400"
    elif mos is not None and mos < -15:
        value_signal = "AVOID / OVERVALUED"
        value_type = "bearish"
        val_color = "text-red-400"
    else:
        value_signal = "ACCUMULATE / FAIR"
        value_type = "neutral"
        val_color = "text-amber-400"

    mos_str = f"+{mos:.1f}%" if (mos is not None and mos > 0) else f"{mos:.1f}%" if mos is not None else "N/A"
    fv_str = f"Rp {int(intrinsic_val):,}" if intrinsic_val else "N/A"
    
    catalyst_parts = []
    if roe is not None:
        roe_val = roe * 100 if roe < 1 else roe
        catalyst_parts.append(f"ROE {roe_val:.1f}%")
    if per is not None:
        catalyst_parts.append(f"PER {per:.1f}x")
    catalyst_str = ", ".join(catalyst_parts) if catalyst_parts else "Fundamental Stabil"

    value_bullets = []
    if mos is not None and mos > 0:
        value_bullets.append(f"Saham **{comp}** diperdagangkan di bawah nilai wajarnya dengan **Margin of Safety (MOS) positif (+{mos:.1f}%)**.")
        value_bullets.append(f"Estimasi Nilai Fair Value (Harga Wajar Intrinsik) berada pada level **{fv_str}**.")
        value_bullets.append(f"Katalis fundamental didukung oleh rasio profitabilitas perusahaan ({catalyst_str}).")
        value_bullets.append("Sangat menarik untuk **INVESTASI JANGKA PANJANG** dengan strategi DCA (Dollar Cost Averaging).")
    elif mos is not None and mos < 0:
        value_bullets.append(f"Saham **{comp}** tergolong **SANGAT MAHAL (Overvalued)** dibanding nilai intrinsiknya.")
        value_bullets.append(f"Margin of Safety (MOS) bernilai **NEGATIF ({mos:.1f}%)**, tidak ada ruang perlindungan valuasi.")
        value_bullets.append(f"Meskipun kinerja perusahaan tergolong ({catalyst_str}), harga saham pasar saat ini sudah tergolong *priced-in*.")
        value_bullets.append(f"Disarankan **WAIT FOR CORRECTION** hingga harga pasar mendekati Fair Value di **{fv_str}**.")
    else:
        value_bullets.append(f"Saham ini dihargai mendekati nilai wajarnya dengan status **{val_status}**.")
        value_bullets.append(f"Estimasi Fair Value berada di sekitar **{fv_str}**.")
        value_bullets.append(f"Metrics fundamental perusahaan saat ini: {catalyst_str}.")
        value_bullets.append("Disarankan melakukan evaluasi kinerja berkala dan melakukan akumulasi saat ada koreksi teknikal.")

    value_data = {
        "signal": value_signal,
        "signal_type": value_type,
        "metrics": [
            { "label": "Status Valuasi", "value": val_status.upper(), "color": val_color },
            { "label": "Nilai Fair Value", "value": fv_str, "color": "text-cyan-400" },
            { "label": "Margin of Safety", "value": mos_str, "color": val_color },
            { "label": "Katalis", "value": catalyst_str, "color": "text-slate-200" }
        ],
        "bullets": value_bullets
    }

    return {
        "scalping": scalping_data,
        "swing": swing_data,
        "value_investing": value_data
    }
