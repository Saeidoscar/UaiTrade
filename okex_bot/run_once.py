"""Run one paper-analysis cycle.

Usage:
    python -m okex_bot.run_once

By default this fetches public BTC-USDT candles and prints a candidate setup.
It never sends a live order. Live mode also requires an explicit confirmation
string and should only be enabled after paper testing and signature validation.
"""

import argparse
import hashlib
import json
import math

from .client import OkexClient
from .config import BotConfig
from .strategy import find_long_setup


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", help="Proposal id printed by a previous run.")
    args = parser.parse_args()
    config = BotConfig()
    client = OkexClient(config)
    try:
        weekly = client.candles("1w", max(config.box_lookback_weeks + 25, 40))
        four_hour = client.candles("4h", 240)
        setup = find_long_setup(
            weekly,
            four_hour,
            target_r=config.target_r,
            lookback_weeks=config.box_lookback_weeks,
        )
        result = {"mode": "paper" if config.paper else "live", "setup": setup.__dict__}

        if setup.signal:
            account = config.assumed_equity_usdt
            risk_cash = account * config.account_risk_pct / 100
            info = next(
                item for item in client.symbol_info() if item["symbol"] == config.symbol
            )
            min_qty = float(info["minQty"])
            price = float(setup.entry)
            min_order_loss = min_qty * abs(price - float(setup.stop))
            result["sizing"] = {
                "assumed_equity_usdt": account,
                "risk_budget_usdt": risk_cash,
                "min_exchange_qty": min_qty,
                "min_order_notional_usdt": min_qty * price,
                "min_order_stop_loss_usdt": min_order_loss,
                "trade_allowed": min_order_loss <= account * config.max_risk_pct / 100,
            }
            proposal_payload = {
                "symbol": config.symbol,
                "side": "BUY",
                "entry": setup.entry,
                "stop": setup.stop,
                "target": setup.target,
                "risk_r": setup.risk_r,
                "strategy": "BTC Action Rider",
            }
            proposal_id = hashlib.sha256(
                json.dumps(proposal_payload, sort_keys=True).encode()
            ).hexdigest()[:12]
            result["trade_proposal"] = {
                "id": proposal_id,
                "status": (
                    "confirmed"
                    if args.confirm == proposal_id
                    else "pending_user_confirmation"
                ),
                "confirmation_phrase": f"CONFIRM PAPER TRADE {proposal_id}",
                "explanation": (
                    "Long because weekly box breakout, bullish 4h regime, and "
                    "volume confirmation are present. No short signal is allowed."
                ),
                **proposal_payload,
            }
            if result["sizing"]["trade_allowed"] and args.confirm == proposal_id:
                qty = max(min_qty, risk_cash / abs(price - float(setup.stop)))
                qty = math.floor(qty * 1_000_000) / 1_000_000
                result["paper_order"] = client.place_long_limit(
                    f"{qty:.6f}", f"{price:.2f}", confirmed=True
                )
            elif result["sizing"]["trade_allowed"]:
                result["blocked_reason"] = "Waiting for exact user confirmation phrase."
            else:
                result["blocked_reason"] = (
                    "Minimum exchange quantity would exceed the account risk cap."
                )
        print(json.dumps(result, indent=2))
    finally:
        client.close()


if __name__ == "__main__":
    main()
