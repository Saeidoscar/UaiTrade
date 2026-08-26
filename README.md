# UaiTrade

UaiTrade is a paper-first AI trading cockpit for researching strategies, connecting exchange accounts, monitoring positions, and gradually moving toward automation.

## Current status

This repository contains the first runnable product slice: a dependency-light dashboard prototype with:

- Exchange onboarding flow with read-only credentials guidance
- Trading-pair selection
- Strategy prompt and notebook/tool upload entry point
- Portfolio performance, risk budget, positions, and agent activity UI
- Paper-mode controls for starting a run and simulated wallet top-ups
- Strategy lab preview with APR, win-rate, and risk-oriented language

No live exchange orders are sent by this prototype. The safe execution boundary should be implemented behind a server-side service before real credentials or trading permissions are enabled.

## Run locally

Requirements: Node.js 18+.

```bash
npm run dev
```

Then open the local URL printed by `serve`.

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

The product workflow takes inspiration from public projects such as Freqtrade, OpenTrader, and BEC: paper/dry-run defaults, exchange adapters, backtesting, risk controls, and dashboards. UaiTrade's implementation is original and does not vendor their source code.

## Disclaimer

Trading is risky. Backtests and projected APR are not promises of future results. Keep live permissions disabled until you understand the execution, risk, and reconciliation behavior.
