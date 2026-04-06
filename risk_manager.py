from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

@dataclass
class RiskDecision:
    approved: bool
    reason: str
    position_size: float = 0.0
    side: str = ""
    stop_loss_price: float = 0.0
    take_profit_price: float = 0.0

class RiskManager:
    def __init__(self, cfg: dict, state: dict):
        self.cfg = cfg
        self.state = state
        self.risk = cfg["risk"]
        self.trading = cfg["trading"]

    def _cooldown_active(self) -> bool:
        last_trade_at = self.state.get("last_trade_at")
        if not last_trade_at:
            return False
        last_dt = datetime.fromisoformat(last_trade_at.replace("Z", "+00:00"))
        cooldown = timedelta(minutes=int(self.risk.get("cooldown_minutes", 30)))
        return datetime.now(timezone.utc) < last_dt + cooldown

    def _daily_loss_hit(self, balance: float) -> bool:
        start_day_balance = float(self.state.get("day_start_balance", balance))
        loss = (start_day_balance - balance) / max(start_day_balance, 1e-9)
        return loss >= float(self.risk.get("daily_loss_limit_pct", 0.03))

    def _drawdown_hit(self, balance: float) -> bool:
        peak = float(self.state.get("equity_peak", balance))
        dd = (peak - balance) / max(peak, 1e-9)
        return dd >= float(self.risk.get("max_drawdown_pct", 0.10))

    def _side_from_signal(self, signal: dict) -> str:
        direction = str(signal.get("direction", "FLAT")).upper()
        if direction == "LONG":
            return "buy"
        if direction == "SHORT" and bool(self.trading.get("allow_short", True)):
            return "sell"
        return ""

    def _compute_size(self, price: float, free_usdt: float, confidence: float, target_fraction: float) -> float:
        risk_per_trade = float(self.risk.get("risk_per_trade", 0.01))
        max_position_fraction = float(self.risk.get("max_position_fraction", 0.20))
        max_notional = float(self.risk.get("max_notional_usdt", 500))
        stop_loss_pct = float(self.risk.get("stop_loss_pct", 0.015))
        min_conf = max(float(self.risk.get("min_confidence", 0.55)), 1e-9)

        confidence_scale = max(0.5, min(1.25, confidence / min_conf))
        desired_fraction = min(max_position_fraction, abs(target_fraction)) * confidence_scale
        capital_cap = free_usdt * desired_fraction
        risk_cap = (free_usdt * risk_per_trade) / max(stop_loss_pct, 1e-9)
        notional = min(capital_cap, risk_cap, max_notional)
        return max(notional / max(price, 1e-9), 0.0)

    def evaluate(self, signal: dict, price: float, free_usdt: float, open_positions_count: int) -> RiskDecision:
        confidence = float(signal.get("confidence", 0.0))
        min_conf = float(self.risk.get("min_confidence", 0.55))
        if confidence < min_conf:
            return RiskDecision(False, f"confidence {confidence:.3f} < min_confidence {min_conf:.3f}")
        if self._cooldown_active():
            return RiskDecision(False, "cooldown active")
        if open_positions_count >= int(self.trading.get("max_open_positions", 1)):
            return RiskDecision(False, "max_open_positions reached")
        if self._daily_loss_hit(free_usdt):
            return RiskDecision(False, "daily loss limit reached")
        if self._drawdown_hit(free_usdt):
            return RiskDecision(False, "max drawdown reached")

        side = self._side_from_signal(signal)
        if not side:
            return RiskDecision(False, "no tradable side from signal")

        target_fraction = float(signal.get("target_position_fraction", 0.0))
        size = self._compute_size(price, free_usdt, confidence, target_fraction)
        if size <= 0:
            return RiskDecision(False, "computed size <= 0")

        sl_pct = float(self.risk.get("stop_loss_pct", 0.015))
        tp_pct = float(self.risk.get("take_profit_pct", 0.03))
        if side == "buy":
            stop_loss = price * (1 - sl_pct)
            take_profit = price * (1 + tp_pct)
        else:
            stop_loss = price * (1 + sl_pct)
            take_profit = price * (1 - tp_pct)

        return RiskDecision(True, "approved", size, side, stop_loss, take_profit)
