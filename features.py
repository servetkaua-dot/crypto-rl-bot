from __future__ import annotations

import numpy as np
import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import MACD, SMAIndicator
from ta.volatility import AverageTrueRange

FEATURE_COLUMNS = [
    "ret_1",
    "ret_3",
    "ret_12",
    "sma_20",
    "sma_50",
    "rsi_14",
    "macd",
    "atr_14",
    "volume",
    "vol_mean_20",
    "vol_spike",
    "trend_strength",
]

def build_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["ret_1"] = out["close"].pct_change(1)
    out["ret_3"] = out["close"].pct_change(3)
    out["ret_12"] = out["close"].pct_change(12)
    out["sma_20"] = SMAIndicator(out["close"], window=20).sma_indicator()
    out["sma_50"] = SMAIndicator(out["close"], window=50).sma_indicator()
    out["rsi_14"] = RSIIndicator(out["close"], window=14).rsi()
    out["macd"] = MACD(out["close"]).macd()
    out["atr_14"] = AverageTrueRange(out["high"], out["low"], out["close"], window=14).average_true_range()
    out["vol_mean_20"] = out["volume"].rolling(20).mean()
    out["vol_spike"] = (out["volume"] / out["vol_mean_20"]).replace([np.inf, -np.inf], np.nan)
    out["trend_strength"] = ((out["sma_20"] - out["sma_50"]) / out["close"]).replace([np.inf, -np.inf], np.nan)
    out["future_ret_1"] = out["close"].shift(-1) / out["close"] - 1.0
    return out.dropna().reset_index(drop=True)
