def calculate_risk(price, support1, resistance1):
    # Mengonversi output harga langsung menjadi Integer agar bersih (.0 hilang)
    buy_low = int(round(support1 * 0.98, 0))
    buy_high = int(round(support1 * 1.02, 0))
    stop_loss = int(round(buy_low * 0.97, 0))
    
    tp1 = int(round(resistance1, 0))
    price = int(round(price, 0))

    # ====================================================
    # FIX LOGIC: Proteksi Jika Harga Sudah Di Bawah Stop Loss
    # ====================================================
    if price <= stop_loss:
        # Jika harga saat ini sudah jebol SL, maka transaksi ini tidak memiliki reward yang valid
        risk = price - stop_loss  # Akan menghasilkan minus atau nol
        reward = tp1 - price
        rr_ratio = 0.0
        risk_score = 40
    else:
        # Kondisi Normal (Harga di atas Stop Loss)
        risk = price - stop_loss
        reward = tp1 - price
        
        # Amankan pembagian jika ada kondisi langka nilai risk tepat 0
        if risk == 0:
            rr_ratio = 0.0
        else:
            rr_ratio = round(reward / risk, 2)
            
        # Pemetaan Skor Berdasarkan Rasio Risk Reward
        if rr_ratio < 1.0:
            risk_score = 40
        elif rr_ratio < 1.5:
            risk_score = 60
        elif rr_ratio < 2.0:
            risk_score = 80
        else:
            risk_score = 100

    return {
        "buy_low": buy_low,
        "buy_high": buy_high,
        "stop_loss": stop_loss,
        "tp1": tp1,
        "risk": int(round(risk, 0)),
        "reward": int(round(reward, 0)),
        "rr_ratio": rr_ratio,
        "risk_score": risk_score
    }