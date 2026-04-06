from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import gymnasium as gym
import numpy as np
import pandas as pd

from features import FEATURE_COLUMNS

@dataclass
class TradingCosts:
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005

class SingleStrategyEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, df: pd.DataFrame, strategy_name: str, fee_rate: float = 0.001, slippage_rate: float = 0.0005, max_position_fraction: float = 0.25) -> None:
        super().__init__()
        self.df = df.reset_index(drop=True)
        self.strategy_name = strategy_name
        self.costs = TradingCosts(fee_rate, slippage_rate)
        self.max_position_fraction = float(max_position_fraction)
        self.action_space = gym.spaces.Discrete(3)
        self.observation_space = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(len(FEATURE_COLUMNS),), dtype=np.float32)
        self.idx = 0
        self.position = 0.0

    def _get_obs(self) -> np.ndarray:
        row = self.df.loc[self.idx, FEATURE_COLUMNS]
        return row.astype(np.float32).to_numpy()

    def _action_to_position(self, action: int) -> float:
        if action == 0:
            return -self.max_position_fraction
        if action == 2:
            return self.max_position_fraction
        return 0.0

    def _shaping_bonus(self, row: pd.Series, target_position: float) -> float:
        bonus = 0.0
        if self.strategy_name == "trend":
            if row["trend_strength"] > 0 and target_position > 0:
                bonus += 0.0002
            elif row["trend_strength"] < 0 and target_position < 0:
                bonus += 0.0002
        elif self.strategy_name == "mean_reversion":
            if row["rsi_14"] < 35 and target_position > 0:
                bonus += 0.0002
            elif row["rsi_14"] > 65 and target_position < 0:
                bonus += 0.0002
        elif self.strategy_name == "breakout":
            if row["vol_spike"] > 1.4 and abs(target_position) > 0:
                bonus += 0.0002
        return bonus

    def reset(self, *, seed: Optional[int] = None, options: Optional[dict] = None) -> Tuple[np.ndarray, dict]:
        super().reset(seed=seed)
        self.idx = 0
        self.position = 0.0
        return self._get_obs(), {}

    def step(self, action: int):
        row = self.df.loc[self.idx]
        next_position = self._action_to_position(int(action))
        turn = abs(next_position - self.position)
        gross_ret = float(row["future_ret_1"]) * next_position
        costs = turn * (self.costs.fee_rate + self.costs.slippage_rate)
        reward = gross_ret - costs + self._shaping_bonus(row, next_position)
        self.position = next_position
        self.idx += 1
        terminated = self.idx >= len(self.df) - 1
        truncated = False
        obs = np.zeros(len(FEATURE_COLUMNS), dtype=np.float32) if terminated else self._get_obs()
        info = {"position": self.position, "gross_ret": gross_ret, "costs": costs, "strategy": self.strategy_name}
        return obs, float(reward), terminated, truncated, info

class AllocatorEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, agent_signal_df: pd.DataFrame, fee_rate: float = 0.001, slippage_rate: float = 0.0005) -> None:
        super().__init__()
        self.df = agent_signal_df.reset_index(drop=True)
        self.fee_rate = fee_rate
        self.slippage_rate = slippage_rate
        self.action_space = gym.spaces.Discrete(4)
        self.observation_space = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(6,), dtype=np.float32)
        self.idx = 0
        self.prev_choice = 0

    def _obs(self) -> np.ndarray:
        row = self.df.loc[self.idx]
        return np.array([
            row["trend_signal"],
            row["mean_reversion_signal"],
            row["breakout_signal"],
            row["trend_strength"],
            row["rsi_14"],
            row["vol_spike"],
        ], dtype=np.float32)

    def reset(self, *, seed: Optional[int] = None, options: Optional[dict] = None):
        super().reset(seed=seed)
        self.idx = 0
        self.prev_choice = 0
        return self._obs(), {}

    def step(self, action: int):
        row = self.df.loc[self.idx]
        reward = 0.0
        if action == 1:
            reward = float(row["future_ret_1"]) * float(row["trend_signal"])
        elif action == 2:
            reward = float(row["future_ret_1"]) * float(row["mean_reversion_signal"])
        elif action == 3:
            reward = float(row["future_ret_1"]) * float(row["breakout_signal"])
        switch_cost = 0.0 if action == self.prev_choice else (self.fee_rate + self.slippage_rate) * 0.25
        reward -= switch_cost
        self.prev_choice = int(action)
        self.idx += 1
        terminated = self.idx >= len(self.df) - 1
        truncated = False
        obs = np.zeros(6, dtype=np.float32) if terminated else self._obs()
        return obs, float(reward), terminated, truncated, {"choice": int(action)}
