# UaiTrade

UaiTrade is a paper-first AI trading cockpit for researching strategies, connecting exchange accounts, monitoring positions, and gradually moving toward automation.

## Current status

This repository contains a runnable dashboard prototype plus a safe local API boundary with:

- Exchange onboarding flow with read-only credentials guidance
- Trading-pair selection
- Strategy prompt and notebook/tool upload entry point
- Portfolio performance, risk budget, positions, and agent activity UI
- Paper-mode controls for starting a run and simulated wallet top-ups
- Strategy lab preview with APR, win-rate, and risk-oriented language
- Ollama adapter for free/local AI research
- Read-only Freqtrade status probe
- Paper-run intent endpoint
- Formalized BTC Action Rider strategy specification and first-pass Freqtrade strategy
- Minimal OK-EX BTC-USDT long-only paper bot with minimum-order risk blocking
- Explicit per-trade proposal, explanation, and confirmation gate
- Historical-candle calibration with win rate, R expectancy, and cautious APR estimates
- Connected browser user flow: scan, review, exact-phrase confirm, and paper execute
- Persistent SQLite paper broker for wallet, orders, positions, fills, P&L, and audit events

No live exchange orders are sent by this prototype. The included Freqtrade configuration is explicitly `dry_run: true`.

## Run locally

Requirements: Node.js 18+.

```bash
npm run dev
```

Then open the local URL printed by `serve`.

The dashboard expects the API at `http://localhost:8000`. Start both in
separate terminals:

```bash
uvicorn backend.app.main:app --reload
npm run dev
```

Click **Start a run** to scan current BTC candles. The UI shows the proposal
before execution and requires the exact confirmation phrase.

### Start the local API

Requirements: Python 3.11+ and (optionally) Ollama.

```bash
python -m pip install -e .
uvicorn backend.app.main:app --reload
```

For the free local model path, install Ollama and run:

```bash
ollama pull qwen3:4b
```

The default model provider is Ollama and the default mode is paper trading.

The direct OK-EX paper bot lives in
[okex_bot/README.md](okex_bot/README.md). It is separate from the Freqtrade
adapter because the supplied OK-EX docs use their own `/fhapi` private routes
and HMAC header scheme.

Every proposed trade must show its rationale, entry, stop, target, R/R,
historical win rate, sample size, and APR estimate when the sample is eligible.
The proposal cannot execute until the user submits its exact confirmation
phrase. The model can calibrate bounded parameters from past candles, but this
is parameter search—not guaranteed training—and calibrated settings must be
tested on unseen data.

## Persistent paper broker

The paper broker stores its SQLite database at
`data/uaitrade-paper.db` (ignored by Git). It starts with the configured
`UAI_PAPER_INITIAL_BALANCE` and persists:

- account cash, equity, realized P&L, and fees
- filled paper orders and their proposal IDs
- open/closed long positions with stop and target
- mark-price updates and stop/target closures
- an append-only audit event feed

Useful API routes:

```text
GET  /api/paper/account
GET  /api/paper/positions
GET  /api/paper/orders
GET  /api/paper/events
POST /api/paper/mark
```

This is still a simulated broker. It does not send orders to OK-EX or any
other exchange.

## BTC Action Rider

The user's long-only BTC futures approach is documented in
[strategies/btc-action-rider.md](strategies/btc-action-rider.md) and captured in
[strategies/btc-action-rider.json](strategies/btc-action-rider.json). A first-pass
Freqtrade implementation lives at
[freqtrade/user_data/strategies/BtcActionRider.py](freqtrade/user_data/strategies/BtcActionRider.py).

The implementation uses mechanical proxies for boxes, breakouts, trend regime,
volume confirmation, and invalidation. Human-drawn trendlines and nuanced
structure judgment still need a backtest review before they are treated as
equivalent to the discretionary process.

## Product direction

The architecture is intentionally split into four future services:

1. `web`: onboarding, strategy lab, portfolio dashboard, and controls.
2. `research`: backtesting, notebook parsing, market-data retrieval, and strategy ranking.
3. `execution`: exchange adapters, paper broker, order intents, reconciliation, and kill switches.
4. `agent`: a model-agnostic planner that can use local/free models first, with a paid model as an optional fallback.

Recommended next implementation steps:

- Add a FastAPI or Node API with encrypted-at-rest secrets and strict read-only validation.
- Add CCXT adapters behind an allowlisted exchange interface.
- Add a paper broker and deterministic event log before any live execution.
- Add backtest metrics with confidence intervals; do not present historical APR/win rate as a guarantee.
- Add approval gates for live orders, daily loss limits, max position size, and an emergency stop.
- Add a model adapter interface supporting Ollama or other local/open models to keep inference cost low.

## Inspiration and licensing

Freqtrade is used as an external containerized engine rather than copied into this repository. This keeps UaiTrade's frontend and API code original while allowing Freqtrade's dry-run, exchange adapters, and backtesting capabilities to be integrated behind a clear boundary. Review Freqtrade's GPLv3 obligations before distributing a combined product.

## Disclaimer

Trading is risky. Backtests and projected APR are not promises of future results. Keep live permissions disabled until you understand the execution, risk, and reconciliation behavior.
