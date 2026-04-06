from __future__ import annotations

from dataclasses import dataclass

@dataclass
class PaperOrderResult:
    status: str
    symbol: str
    side: str
    amount: float
    fill_price: float
    notional: float
    reduce_only: bool = False

class PaperBroker:
    def __init__(self, fee_rate: float, slippage_rate: float):
        self.fee_rate = float(fee_rate)
        self.slippage_rate = float(slippage_rate)

    def execute_market(self, symbol: str, side: str, amount: float, mark_price: float, reduce_only: bool = False) -> PaperOrderResult:
        fill_price = mark_price * (1 + self.slippage_rate if side.lower() == "buy" else 1 - self.slippage_rate)
        notional = amount * fill_price
        return PaperOrderResult("filled", symbol, side.lower(), float(amount), float(fill_price), float(notional), bool(reduce_only))
