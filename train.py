from __future__ import annotations

from pathlib import Path
import yaml
from stable_baselines3 import PPO

from data_loader import fetch_ohlcv
from envs import AllocatorEnv, SingleStrategyEnv
from features import build_features

def train_single_agent(df, strategy_name, cfg):
    env = SingleStrategyEnv(
        df,
        strategy_name=strategy_name,
        fee_rate=0.001,
        slippage_rate=cfg["risk"]["slippage_rate"],
        max_position_fraction=cfg["risk"]["max_position_fraction"],
    )
    model = PPO("MlpPolicy", env, verbose=0, seed=cfg["training"]["seed"])
    model.learn(total_timesteps=cfg["training"]["total_timesteps"])
    return model

def infer_agent_signals(df, model, strategy_name, cfg):
    env = SingleStrategyEnv(
        df,
        strategy_name=strategy_name,
        fee_rate=0.001,
        slippage_rate=cfg["risk"]["slippage_rate"],
        max_position_fraction=cfg["risk"]["max_position_fraction"],
    )
    obs, _ = env.reset()
    out = []
    done = False
    while not done:
        action, _ = model.predict(obs, deterministic=True)
        position = env._action_to_position(int(action))
        out.append(position)
        obs, _, terminated, truncated, _ = env.step(int(action))
        done = terminated or truncated
    out.append(0.0)
    return out[:len(df)]

def main():
    cfg = yaml.safe_load(open("config.yaml", "r", encoding="utf-8"))
    model_dir = Path(cfg["training"]["models_dir"])
    model_dir.mkdir(parents=True, exist_ok=True)

    raw = fetch_ohlcv(
        symbol=cfg["exchange"]["symbol"],
        timeframe=cfg["exchange"]["timeframe"],
        limit=cfg["exchange"]["limit"],
        market_type=cfg["exchange"]["market_type"],
    )
    df = build_features(raw)
    split = int(len(df) * cfg["training"]["train_split"])
    train_df = df.iloc[:split].reset_index(drop=True)
    test_df = df.iloc[split:].reset_index(drop=True)

    trained = {}
    for name in ["trend", "mean_reversion", "breakout"]:
        model = train_single_agent(train_df, name, cfg)
        model.save(str(model_dir / f"{name}_agent"))
        trained[name] = model
        print(f"trained {name}")

    allocator_input = test_df.copy()
    allocator_input["trend_signal"] = infer_agent_signals(test_df, trained["trend"], "trend", cfg)
    allocator_input["mean_reversion_signal"] = infer_agent_signals(test_df, trained["mean_reversion"], "mean_reversion", cfg)
    allocator_input["breakout_signal"] = infer_agent_signals(test_df, trained["breakout"], "breakout", cfg)
    allocator_input = allocator_input[["trend_signal","mean_reversion_signal","breakout_signal","trend_strength","rsi_14","vol_spike","future_ret_1"]].dropna().reset_index(drop=True)

    allocator_env = AllocatorEnv(allocator_input, fee_rate=0.001, slippage_rate=cfg["risk"]["slippage_rate"])
    allocator = PPO("MlpPolicy", allocator_env, verbose=0, seed=cfg["training"]["seed"])
    allocator.learn(total_timesteps=max(10000, cfg["training"]["total_timesteps"] // 2))
    allocator.save(str(model_dir / "allocator_agent"))
    print("trained allocator")

if __name__ == "__main__":
    main()
