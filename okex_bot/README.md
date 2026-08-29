# OK-EX BTC bot

This is a minimal long-only BTC-USDT futures bot for paper analysis. It uses
the OK-EX endpoints described in the supplied documentation:

- Public candles: `/fapi/v1/candle`
- Public symbols: `/fapi/v1/symbols`
- Private account: `/fhapi/v1/margin/account`
- Private positions: `/fhapi/v1/positions/open`
- Private leverage: `/fhapi/v1/leverage`
- Private order: `/fhapi/v1/order`

The strategy uses the weekly box as the thesis and 4h candles for bullish
confirmation. It refuses a trade when the exchange minimum quantity would
exceed the configured account-risk limit.

## Put credentials in a local `.env`

Copy `.env.example` to `.env` and fill these on your own machine. On
PowerShell:

```powershell
Copy-Item .env.example .env
notepad .env
```

In `.env`, set:

```dotenv
OKEX_BASE_URL=https://api.ok-ex.io
OKEX_API_KEY=your_api_key_here
OKEX_API_SECRET=your_api_secret_here
UAI_ASSUMED_EQUITY_USDT=20
UAI_ENABLE_LIVE_ORDERS=false
```

Never put credentials in `index.html`, `app.js`, GitHub, a notebook, or a
browser chat. `.env` is ignored by Git.

## Run paper analysis

```bash
python -m okex_bot.run_once
```

The output explains whether a long setup exists and whether a $20 account can
meet the exchange minimum quantity without violating the risk cap.

If a setup is found, the first run prints a proposal id and exact confirmation
phrase. Re-run only after reviewing the proposal:

```bash
python -m okex_bot.run_once --confirm PROPOSAL_ID
```

Without that exact id, no paper or live order function is called.

## Research and APR estimates

`research/backtest.py` performs bounded parameter calibration on historical
candles. It reports trade count, wins, losses, win rate, average R, expectancy,
total R, and an APR estimate only when at least 30 historical trades exist.
APR is a historical estimate, not a forecast or guarantee.

## Live mode

Live orders are intentionally locked. Before considering it:

1. Keep `UAI_ENABLE_LIVE_ORDERS=false` and validate paper results.
2. Confirm the exchange's exact HMAC canonical string; the supplied page lists
   the required headers but not the precise payload construction.
3. Create a restricted API key with withdrawals disabled and IP allowlisting.
4. Set `UAI_ENABLE_LIVE_ORDERS=true` and
   `UAI_LIVE_CONFIRMATION=I_UNDERSTAND_LIVE_RISK`.

This bot does not guarantee profitability and is not suitable for unattended
live trading without additional reconciliation, stop-order handling, retries,
rate-limit backoff, and a kill switch.
