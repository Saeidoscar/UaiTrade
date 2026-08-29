# BTC Action Rider — long-only business logic

Status: paper/backtest specification. This is a formal translation of the
user's discretionary BTC/USDT futures process; it is not financial advice or
a promise of returns.

## Objective

Trade BTC/USDT perpetual futures long-only, riding confirmed upward price
action rather than predicting reversals. Use the weekly chart for the major
box and breakout thesis, then the 4h chart for confirmation and staged swing
entries. Target 3R–5R, default 4R. A 30%–50% win rate is acceptable only if
expectancy remains positive after fees, funding, and slippage.

## Timeframes and market

- Instrument: BTC/USDT perpetual futures.
- Thesis: weekly candles.
- Confirmation/execution: 4h candles.
- Optional refinement: 1h, only after a 4h signal.
- Direction: long only; never open shorts.
- Margin: isolated.
- Paper leverage cap: 5x. Leverage is capped exposure, not the account-risk
  budget.

## Market structure

### Bullish regime

All conditions must hold:

1. Weekly close is above weekly EMA(20), or a fresh box breakout has reclaimed
   weekly EMA(20).
2. 4h close is above 4h EMA(200).
3. 4h EMA(50) is above EMA(200).
4. Confirmed swing structure is making higher lows.

If weekly and 4h context conflict, stand aside.

### Weekly box

- Use 8–20 completed weekly candles.
- `box_high` is the highest high; `box_low` is the lowest low.
- Valid width is 10%–45%.
- At least 60% of weekly closes must remain inside the range.
- Reject boxes with sharp range expansion or abnormal volume.

The rectangle in the supplied TradingView screenshot is a hypothesis to
validate, not a hardcoded level. Recalculate it from historical data and let
the user confirm or override it.

### Levels and trendline

- A horizontal level needs at least two confirmed swing points within 0.5%.
- A rising trendline needs at least two confirmed rising swing lows.
- A trendline is context only. A break below it vetoes new longs; it never
  creates a short signal.

## Long entry

Open a long only if all are true:

1. The bullish regime is valid.
2. A valid weekly box and upper boundary exist.
3. A completed weekly candle closes above `box_high`, or a 4h candle closes
   above it after the weekly breakout is established.
4. The 4h confirmation candle closes above EMA(50).
5. Breakout volume is at least 1.1x the 4h 20-candle average.
6. The breakout is no more than 2.0 ATR above the level.
7. Funding, spread, liquidity, and data-quality checks pass.
8. Planned stop, target, and size satisfy the risk rules.

Prefer a retest of the broken weekly box high as support followed by a bullish
4h close. A direct breakout entry is allowed only if the candle closes in its
upper third and the stop distance is acceptable.

## Chunked entry

One position equals one risk budget, divided into at most three chunks:

- A: 33% of planned position on confirmed 4h continuation.
- B: 42% on a successful retest of the weekly box high.
- C: 25% only after a new higher low and another bullish 4h close.

Chunking must never increase total planned risk. Never add to a losing trade.

## Stop, target, and invalidation

- Stop: below the retest low / broken resistance, plus `0.25 * ATR(14)`.
- Skip if stop distance is under 0.8% or over 4.0% of entry price.
- Target: default 4R; permitted range 3R–5R.
- Place stop and target before entry.
- At 1R, moving stop to breakeven is allowed only if continuation structure
  remains intact.
- Never widen a stop or average down.
- Invalidate if price closes back inside the broken box and fails the retest,
  or the bullish trend filter flips.

## Risk controls

- Risk per trade: 0.50% of equity.
- Hard maximum: 0.75%.
- Maximum BTC positions: 1.
- Daily loss lockout: 1.50%.
- Weekly loss lockout: 4.00%.
- After 3 consecutive losses: pause new entries for 24 hours.
- Size from stop distance, fees, and slippage; do not size from leverage.
- If required notional exceeds the 5x cap, skip the setup.
- Liquidation must remain materially beyond the stop.

```text
risk_cash = equity * risk_per_trade
cost_buffer = entry_price * 0.0015
position_size_btc = risk_cash / (abs(entry_price - stop_price) + cost_buffer)
```

## Vetoes

Do not trade when the setup is countertrend, the weekly breakout is
unconfirmed, the retest failed, the range is unclear, volume is weak, the
move is extended, data/liquidity is degraded, loss lockout is active, or
expected reward is below 3R after costs.

The agent may identify and explain setups, but may not change risk limits,
open shorts, widen stops, average down, invent data, or convert paper mode to
live mode.
