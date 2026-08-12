import pandas as pd
from modules.scoring import calculate_final_score

def calculate_historical_trends(df, value_score, risk_data, days=30):
    """
    Calculates historical scores for the last N days.
    Assumes `df` already contains technical indicators computed by `calculate_technical`.
    """
    trends = []
    
    # Ensure we only process up to available rows, max 30
    tail_df = df.tail(days)
    
    # We also need the previous close for volume scoring
    for i in range(len(tail_df)):
        row = tail_df.iloc[i]
        date_str = row.name.strftime('%Y-%m-%d') if hasattr(row.name, 'strftime') else str(row.name)
        
        price = float(row["Close"])
        ema20 = float(row["EMA20"]) if not pd.isna(row["EMA20"]) else price
        ema50 = float(row["EMA50"]) if not pd.isna(row["EMA50"]) else price
        ema200 = float(row["EMA200"]) if not pd.isna(row["EMA200"]) else price
        rsi = float(row["RSI"]) if not pd.isna(row["RSI"]) else 50
        macd = float(row["MACD"]) if not pd.isna(row["MACD"]) else 0
        macd_signal = float(row["MACD_SIGNAL"]) if not pd.isna(row["MACD_SIGNAL"]) else 0
        volume = float(row["Volume"]) if not pd.isna(row["Volume"]) else 0
        volume_ma20 = float(row["VOL_MA20"]) if not pd.isna(row["VOL_MA20"]) else 0
        
        # Calculate close_change
        if i > 0:
            close_change = price - float(tail_df.iloc[i-1]["Close"])
        else:
            # For the first element in our tail, get the one before it from the original df if possible
            idx = df.index.get_loc(row.name)
            if idx > 0:
                close_change = price - float(df.iloc[idx-1]["Close"])
            else:
                close_change = 0
                
        # Replicate technical scoring logic
        ema_score = 0
        if price > ema20: ema_score += 10
        if price > ema50: ema_score += 10
        if price > ema200: ema_score += 10
            
        rsi_score = 0
        if rsi > 80: rsi_score = 5
        elif rsi > 70: rsi_score = 10
        elif rsi > 60: rsi_score = 20
        elif rsi > 50: rsi_score = 15
        elif rsi > 40: rsi_score = 10
        elif rsi > 30: rsi_score = 5
        
        macd_score = 0
        if macd > macd_signal: macd_score = 25
            
        volume_score = 0
        if volume > volume_ma20:
            if close_change >= 0:
                volume_score = 25
            else:
                volume_score = 5
                
        tech_score = ema_score + rsi_score + macd_score + volume_score
        
        # Calculate Risk Score for historical logic
        risk_score = risk_data.risk_score if hasattr(risk_data, 'risk_score') else risk_data.get("risk_score", 0)
        
        # Final Score
        final_sc = calculate_final_score(value_score, tech_score, risk_score)
        
        trends.append({
            "date": date_str,
            "value_score": value_score,
            "technical_score": tech_score,
            "final_score": final_sc.final_score
        })
        
    return trends
