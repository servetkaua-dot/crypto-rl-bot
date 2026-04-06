from __future__ import annotations

from paper_broker import PaperBroker
from utils import utc_now_iso

class ExecutionEngine:
    def __init__(self, cfg: dict, client):
        self.cfg = cfg
        self.client = client
        self.paper_mode = bool(cfg["risk"].get("paper_mode", True))
        self.paper = PaperBroker(
            fee_rate=0.001,
            slippage_rate=cfg["risk"].get("slippage_rate", 0.0005),
        )

    def place_entry(self, symbol: str, side: str, amount: float, mark_price: float):
        if self.paper_mode:
            result = self.paper.execute_market(symbol, side, amount, mark_price, reduce_only=False)
            return {
                "mode": "paper",
                "timestamp": utc_now_iso(),
                "status": result.status,
                "symbol": result.symbol,
                "side": result.side,
                "amount": result.amount,
                "fill_price": result.fill_price,
                "notional": result.notional,
            }

        order = self.client.create_market_order(symbol, side, amount, reduce_only=False)
        avg = order.get("average") or mark_price
        return {
            "mode": "live",
            "timestamp": utc_now_iso(),
            "status": order.get("status", "submitted"),
            "symbol": symbol,
            "side": side,
            "amount": amount,
            "fill_price": avg,
            "notional": avg * amount,
            "raw_order_id": order.get("id"),
        }
