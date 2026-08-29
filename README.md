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

No live exchange orders are sent by this prototype. The included Freqtrade configuration is explicitly `dry_run: true`.

## Run locally

Requirements: Node.js 18+.

```bash
npm run dev
```

Then open the local URL printed by `serve`.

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
