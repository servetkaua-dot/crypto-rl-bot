from __future__ import annotations

import ccxt
import pandas as pd

def fetch_ohlcv(symbol: str, timeframe: str = "1h", limit: int = 1500, market_type: str = "future") -> pd.DataFrame:
    exchange = ccxt.binance({
        "enableRateLimit": True,
        "options": {"defaultType": market_type},
    })
    rows = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    return df
