from __future__ import annotations

from datetime import datetime, timezone
import yaml

from exchange_client import BinanceClient
from executor import ExecutionEngine
from risk_manager import RiskManager
from utils import append_csv, append_text, load_json, save_json, utc_now_iso

def count_open_positions(positions, symbol: str) -> int:
    count = 0
    for p in positions or []:
        p_symbol = p.get("symbol") or p.get("info", {}).get("symbol")
        contracts = float(p.get("contracts") or p.get("info", {}).get("positionAmt") or 0.0)
        if p_symbol and symbol.replace("/", "") in str(p_symbol).replace("/", "") and abs(contracts) > 0:
            count += 1
    return count

def refresh_day_state(state: dict, current_balance: float) -> dict:
    today = datetime.now(timezone.utc).date().isoformat()
    if state.get("day") != today:
        state["day"] = today
        state["day_start_balance"] = current_balance
    peak = float(state.get("equity_peak", current_balance))
    state["equity_peak"] = max(peak, current_balance)
    return state

def main():
    cfg = yaml.safe_load(open("config.yaml", "r", encoding="utf-8"))
    symbol = cfg["trading"]["symbol"]
    logs_cfg = cfg["logging"]
    state = load_json(logs_cfg["state_json"], default={})

    client = BinanceClient(cfg)
    client.load_markets()
    client.set_leverage_if_supported(symbol, int(cfg["trading"].get("leverage", 2)))
    client.set_margin_mode_if_supported(cfg["trading"].get("margin_mode", "isolated"), symbol)

    ticker = client.fetch_ticker(symbol)
    last_price = float(ticker["last"])
    balance = client.fetch_balance()
    free_usdt = float(balance.get("USDT", {}).get("free", 0.0) or balance.get("total", {}).get("USDT", 0.0) or 0.0)

    state = refresh_day_state(state, free_usdt)
    positions = client.fetch_positions([symbol])
    open_positions_count = count_open_positions(positions, symbol)
    signal = load_json("signal.json", default={})

    rm = RiskManager(cfg, state)
    decision = rm.evaluate(signal, price=last_price, free_usdt=free_usdt, open_positions_count=open_positions_count)

    append_text(logs_cfg["decisions_log"], f"{utc_now_iso()} | symbol={symbol} | decision={decision.approved} | reason={decision.reason}")

    if not decision.approved:
        save_json(logs_cfg["state_json"], state)
        print(f"SKIP: {decision.reason}")
        return

    engine = ExecutionEngine(cfg, client)
    result = engine.place_entry(symbol, decision.side, decision.position_size, last_price)

    state["last_trade_at"] = utc_now_iso()
    state["last_trade_symbol"] = symbol
    state["last_trade_side"] = decision.side

    append_csv(logs_cfg["trades_csv"], {
        "timestamp": result["timestamp"],
        "mode": result["mode"],
        "symbol": result["symbol"],
        "side": result["side"],
        "amount": round(float(result["amount"]), 8),
        "fill_price": round(float(result["fill_price"]), 8),
        "notional": round(float(result["notional"]), 8),
        "confidence": float(signal.get("confidence", 0.0)),
        "selected_agent": signal.get("selected_agent", ""),
        "target_position_fraction": float(signal.get("target_position_fraction", 0.0)),
        "stop_loss_price": round(float(decision.stop_loss_price), 8),
        "take_profit_price": round(float(decision.take_profit_price), 8),
    })

    save_json(logs_cfg["state_json"], state)

    print("ORDER EXECUTED")
    print(result)
    print({
        "stop_loss_price": decision.stop_loss_price,
        "take_profit_price": decision.take_profit_price,
        "reason": decision.reason,
    })

if __name__ == "__main__":
    main()
