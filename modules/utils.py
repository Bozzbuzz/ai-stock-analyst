import numpy as np
import pandas as pd

def calculate_rsi_wilder(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(com=period - 1, adjust=False).mean()
    avg_loss = loss.ewm(com=period - 1, adjust=False).mean()

    rs = avg_gain / np.where(avg_loss == 0, 0.00001, avg_loss)
    return 100 - (100 / (1 + rs))
