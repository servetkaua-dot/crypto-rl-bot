from __future__ import annotations

import os
import ccxt

class BinanceClient:
    def __init__(self, cfg: dict):
        exchange_cfg = cfg["exchange"]
        default_type = exchange_cfg.get("default_type", "future")
        api_key = os.getenv(exchange_cfg.get("api_key_env", "BINANCE_API_KEY"), "")
        api_secret = os.getenv(exchange_cfg.get("api_secret_env", "BINANCE_API_SECRET"), "")

        self.exchange = ccxt.binance({
            "apiKey": api_key,
            "secret": api_secret,
            "enableRateLimit": True,
            "options": {
                "defaultType": default_type,
                "adjustForTimeDifference": True,
                "recvWindow": exchange_cfg.get("recv_window", 10000),
            },
        })
        self.testnet = bool(exchange_cfg.get("testnet", True))
        if self.testnet and default_type == "future":
            self.exchange.set_sandbox_mode(True)

    def load_markets(self):
        return self.exchange.load_markets()

    def fetch_ticker(self, symbol: str):
        return self.exchange.fetch_ticker(symbol)

    def fetch_balance(self):
        return self.exchange.fetch_balance()

    def set_leverage_if_supported(self, symbol: str, leverage: int):
        try:
            return self.exchange.set_leverage(leverage, symbol)
        except Exception:
            return None

    def set_margin_mode_if_supported(self, margin_mode: str, symbol: str):
        try:
            return self.exchange.set_margin_mode(margin_mode, symbol)
        except Exception:
            return None

    def create_market_order(self, symbol: str, side: str, amount: float, reduce_only: bool = False):
        params = {}
        if reduce_only:
            params["reduceOnly"] = True
        return self.exchange.create_order(symbol, "market", side, amount, None, params)

    def fetch_positions(self, symbols=None):
        try:
            return self.exchange.fetch_positions(symbols)
        except Exception:
            return []
