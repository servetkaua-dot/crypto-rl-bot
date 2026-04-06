from __future__ import annotations

from pathlib import Path
import json
import numpy as np
import yaml
from stable_baselines3 import PPO
from datetime import datetime, timezone

from data_loader import fetch_ohlcv
from features import build_features

def latest_signals(df, max_position_fraction: float):
    row = df.iloc[-1]
    trend_signal = max_position_fraction if row["trend_strength"] > 0 else -max_position_fraction
    mean_reversion_signal = max_position_fraction if row["rsi_14"] < 35 else (-max_position_fraction if row["rsi_14"] > 65 else 0.0)
    breakout_signal = max_position_fraction if row["vol_spike"] > 1.4 and row["ret_1"] >= 0 else (-max_position_fraction if row["vol_spike"] > 1.4 else 0.0)
    return {
        "trend_signal": float(trend_signal),
        "mean_reversion_signal": float(mean_reversion_signal),
        "breakout_signal": float(breakout_signal),
        "trend_strength": float(row["trend_strength"]),
        "rsi_14": float(row["rsi_14"]),
        "vol_spike": float(row["vol_spike"]),
    }

def main():
    cfg = yaml.safe_load(open("config.yaml", "r", encoding="utf-8"))
    model_dir = Path(cfg["training"]["models_dir"])
    raw = fetch_ohlcv(cfg["exchange"]["symbol"], cfg["exchange"]["timeframe"], cfg["exchange"]["limit"], cfg["exchange"]["market_type"])
    df = build_features(raw)
    s = latest_signals(df, cfg["risk"]["max_position_fraction"])
    allocator = PPO.load(str(model_dir / "allocator_agent"))

    obs = np.array([
        s["trend_signal"],
        s["mean_reversion_signal"],
        s["breakout_signal"],
        s["trend_strength"],
        s["rsi_14"],
        s["vol_spike"],
    ], dtype=np.float32)

    action, _ = allocator.predict(obs, deterministic=True)
    mapping = {
        0: ("FLAT", 0.0, "FLAT"),
        1: ("TREND_AGENT", s["trend_signal"], "LONG" if s["trend_signal"] > 0 else "SHORT"),
        2: ("MEAN_REVERSION_AGENT", s["mean_reversion_signal"], "LONG" if s["mean_reversion_signal"] > 0 else ("SHORT" if s["mean_reversion_signal"] < 0 else "FLAT")),
        3: ("BREAKOUT_AGENT", s["breakout_signal"], "LONG" if s["breakout_signal"] > 0 else ("SHORT" if s["breakout_signal"] < 0 else "FLAT")),
    }
    selected_agent, position, direction = mapping[int(action)]

    signal = {
        "symbol": cfg["trading"]["symbol"],
        "selected_agent": selected_agent,
        "target_position_fraction": float(position),
        "direction": direction,
        "confidence": 0.60 if selected_agent != "FLAT" else 0.0,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    with open("signal.json", "w", encoding="utf-8") as f:
        json.dump(signal, f, indent=2)

    print("Signal written to signal.json")
    print(signal)

if __name__ == "__main__":
    main()
