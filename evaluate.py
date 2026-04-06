from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from stable_baselines3 import PPO

from data_loader import fetch_ohlcv
from envs import AllocatorEnv
from features import build_features

def build_base_signals(df, max_position_fraction: float):
    out = df.copy()
    out["trend_signal"] = np.where(out["trend_strength"] > 0, max_position_fraction, -max_position_fraction)
    out["mean_reversion_signal"] = np.select(
        [out["rsi_14"] < 35, out["rsi_14"] > 65],
        [max_position_fraction, -max_position_fraction],
        default=0.0,
    )
    out["breakout_signal"] = np.where(out["vol_spike"] > 1.4, np.sign(out["ret_1"]).replace(0, 1) * max_position_fraction, 0.0)
    return out

def summarize(returns: pd.Series):
    equity = (1 + returns).cumprod()
    total_return = equity.iloc[-1] - 1
    dd = (equity / equity.cummax() - 1).min()
    sharpe = 0.0
    if returns.std() > 1e-12:
        sharpe = (returns.mean() / returns.std()) * np.sqrt(24 * 365)
    return {
        "total_return_pct": round(float(total_return) * 100, 2),
        "max_drawdown_pct": round(float(dd) * 100, 2),
        "annualized_sharpe": round(float(sharpe), 3),
        "trades_estimate": int((returns != 0).sum()),
    }

def main():
    cfg = yaml.safe_load(open("config.yaml", "r", encoding="utf-8"))
    model_dir = Path(cfg["training"]["models_dir"])
    raw = fetch_ohlcv(cfg["exchange"]["symbol"], cfg["exchange"]["timeframe"], cfg["exchange"]["limit"], cfg["exchange"]["market_type"])
    df = build_features(raw)
    split = int(len(df) * cfg["training"]["train_split"])
    test_df = df.iloc[split:].reset_index(drop=True)

    signal_df = build_base_signals(test_df, cfg["risk"]["max_position_fraction"])
    alloc_df = signal_df[["trend_signal","mean_reversion_signal","breakout_signal","trend_strength","rsi_14","vol_spike","future_ret_1"]].dropna().reset_index(drop=True)
    env = AllocatorEnv(alloc_df, fee_rate=0.001, slippage_rate=cfg["risk"]["slippage_rate"])
    allocator = PPO.load(str(model_dir / "allocator_agent"))

    obs, _ = env.reset()
    done = False
    realized = []
    while not done:
        action, _ = allocator.predict(obs, deterministic=True)
        row = alloc_df.loc[env.idx]
        if int(action) == 1:
            step_ret = row["future_ret_1"] * row["trend_signal"]
        elif int(action) == 2:
            step_ret = row["future_ret_1"] * row["mean_reversion_signal"]
        elif int(action) == 3:
            step_ret = row["future_ret_1"] * row["breakout_signal"]
        else:
            step_ret = 0.0
        realized.append(float(step_ret))
        obs, _, terminated, truncated, _ = env.step(int(action))
        done = terminated or truncated

    stats = summarize(pd.Series(realized))
    print("Evaluation summary")
    for k, v in stats.items():
        print(f"{k}: {v}")

if __name__ == "__main__":
    main()
