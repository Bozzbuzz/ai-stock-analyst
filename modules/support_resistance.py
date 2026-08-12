def calculate_support_resistance(df, price, ema20):
    # Ambil data swing structural terdekat
    recent_low_10 = round(df["Low"].tail(10).min(), 0)
    recent_low_20 = round(df["Low"].tail(20).min(), 0)
    absolute_low_120 = round(df["Low"].tail(120).min(), 0)

    # Support 1: Lantai terdekat yang mutlak harus di bawah harga saat ini
    if price < ema20:
        # Jika harga di bawah EMA20, EMA20 adalah resistance, bukan support!
        # Support diukur dari swing low terdekat
        if recent_low_10 < price:
            support_1 = recent_low_10
        elif recent_low_20 < price:
            support_1 = recent_low_20
        else:
            support_1 = round(price * 0.95, 0)
    else:
        # Jika harga di atas EMA20, EMA20 bisa berfungsi sebagai dynamic support
        raw_supp = max(recent_low_10, ema20)
        support_1 = round(raw_supp if raw_supp < price else price * 0.97, 0)

    # Support 2: Lantai sekunder yang lebih dalam
    if support_1 > recent_low_20:
        support_2 = recent_low_20
    else:
        support_2 = absolute_low_120

    # Pastikan Support 2 selalu < Support 1
    if support_2 >= support_1:
        support_2 = round(support_1 * 0.93, 0)

    # Resistance: Atap terdekat di atas harga
    raw_res_1 = round(df["High"].tail(20).max(), 0)
    resistance_1 = raw_res_1 if raw_res_1 > price else round(price * 1.05, 0)

    raw_res_2 = round(df["High"].tail(120).max(), 0)
    resistance_2 = raw_res_2 if raw_res_2 > resistance_1 else round(resistance_1 * 1.08, 0)

    return {
        "support_1": support_1,
        "support_2": support_2,
        "resistance_1": resistance_1,
        "resistance_2": resistance_2
    }
