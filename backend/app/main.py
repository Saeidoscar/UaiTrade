"""Small, paper-first API boundary for the UaiTrade frontend.

This service intentionally exposes research and dry-run controls only. Live
execution should require a separately reviewed approval flow.
"""

from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .approval import confirm_proposal, create_proposal
from .paper_broker import PaperBroker
from okex_bot.client import OkexClient
from okex_bot.config import BotConfig
from okex_bot.strategy import find_long_setup
from research.backtest import calibrate_strategy


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    uai_mode: Literal["paper", "live"] = "paper"
    uai_model_provider: Literal["ollama"] = "ollama"
    uai_model_name: str = "qwen3:4b"
    ollama_base_url: str = "http://localhost:11434"
    freqtrade_base_url: str = "http://localhost:8080"
    freqtrade_username: str = "uaitrade"
    freqtrade_password: str = "change-me"
    uai_paper_initial_balance: float = 20.0


settings = Settings()
app = FastAPI(title="UaiTrade API", version="0.1.0")
paper_broker = PaperBroker(initial_balance=settings.uai_paper_initial_balance)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4173", "http://127.0.0.1:4173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AgentRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)


class PaperRunRequest(BaseModel):
    pairs: list[str] = Field(min_length=1, max_length=20)
    strategy: str = Field(min_length=1, max_length=200)


class TradeProposalRequest(BaseModel):
    pair: str = "BTC-USDT"
    explanation: str = Field(min_length=20, max_length=4000)
    entry: float = Field(gt=0)
    stop: float = Field(gt=0)
    target: float = Field(gt=0)
    risk_r: float = Field(gt=0)
    win_rate_pct: float = Field(ge=0, le=100)
    apr_estimate_pct: float | None = None
    backtest_trades: int = Field(ge=0)


class ConfirmRequest(BaseModel):
    confirmation_phrase: str


class BacktestRequest(BaseModel):
    candles: list[list] = Field(min_length=230, max_length=5000)
    risk_pct: float = Field(default=0.5, gt=0, le=0.75)


class ScanRequest(BaseModel):
    symbol: str = "BTC-USDT"
    lookback_weeks: int = Field(default=12, ge=8, le=20)


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "mode": settings.uai_mode,
        "model": f"{settings.uai_model_provider}/{settings.uai_model_name}",
    }


@app.post("/api/agent/ask")
async def ask_agent(request: AgentRequest) -> dict:
    """Ask a local Ollama model. No exchange credentials are sent here."""
    payload = {
        "model": settings.uai_model_name,
        "prompt": (
            "You are Atlas, a cautious crypto research assistant. "
            "Do not promise returns or place orders. Explain uncertainty. "
            f"User request: {request.prompt}"
        ),
        "stream": False,
    }
    try:
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/generate",
                json=payload,
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=503,
            detail="Ollama is unavailable. Start Ollama and pull the configured model.",
        ) from exc
    body = response.json()
    return {"provider": "ollama", "model": settings.uai_model_name, "answer": body.get("response", "")}


@app.post("/api/paper/runs")
async def start_paper_run(request: PaperRunRequest) -> dict:
    """Return a pending intent; this endpoint never queues an unapproved trade."""
    return {
        "status": "pending_user_confirmation",
        "mode": "paper",
        "pairs": request.pairs,
        "strategy": request.strategy,
        "message": "Review the setup and confirm a specific trade proposal before execution.",
    }


@app.post("/api/paper/proposals")
async def create_trade_proposal(request: TradeProposalRequest) -> dict:
    """Create an explainable proposal; creation never places an order."""
    if request.target <= request.entry or request.stop >= request.entry:
        raise HTTPException(
            status_code=422,
            detail="Long proposal needs stop < entry < target.",
        )
    proposal = create_proposal(request.model_dump())
    proposal["required_review"] = [
        "Verify the weekly box breakout and 4h confirmation.",
        "Verify entry, stop, target, exact R/R, win rate, and sample size.",
        "Confirm the minimum-order loss fits the account risk cap.",
    ]
    return proposal


@app.post("/api/paper/proposals/{proposal_id}/confirm")
async def confirm_trade_proposal(
    proposal_id: str, request: ConfirmRequest
) -> dict:
    """Confirm one proposal; this authorizes paper execution only."""
    try:
        proposal = confirm_proposal(proposal_id, request.confirmation_phrase)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "status": "confirmed_for_paper_only",
        "proposal": proposal,
        "message": "This confirmation authorizes paper execution only.",
    }


@app.post("/api/paper/scan")
async def scan_btc_setup(request: ScanRequest) -> dict:
    """Fetch public candles, evaluate the strategy, and create a reviewable proposal."""
    config = BotConfig()
    config = BotConfig(
        base_url=config.base_url,
        api_key=config.api_key,
        api_secret=config.api_secret,
        symbol=request.symbol,
        paper=True,
        live_confirmation=config.live_confirmation,
        max_leverage=config.max_leverage,
        account_risk_pct=config.account_risk_pct,
        max_risk_pct=config.max_risk_pct,
        box_lookback_weeks=request.lookback_weeks,
        target_r=config.target_r,
        assumed_equity_usdt=config.assumed_equity_usdt,
    )
    client = OkexClient(config)
    try:
        weekly = client.candles("1w", max(request.lookback_weeks + 25, 40))
        four_hour = client.candles("4h", 240)
        setup = find_long_setup(
            weekly,
            four_hour,
            target_r=config.target_r,
            lookback_weeks=request.lookback_weeks,
        )
        if not setup.signal:
            return {"status": "no_setup", "reason": setup.reason}
        backtest = calibrate_strategy(four_hour, risk_pct=config.account_risk_pct)
        rr = (setup.target - setup.entry) / (setup.entry - setup.stop)
        best_metrics = backtest["best"]
        explanation = (
            "Long-only BTC Action Rider proposal. Weekly box breakout is "
            "confirmed by bullish 4h trend and volume. The bot will not short. "
            f"Entry is {setup.entry:.2f}; invalidation stop is {setup.stop:.2f}; "
            f"target is {setup.target:.2f}; planned reward/risk is {rr:.2f}R. "
            "Review historical metrics and minimum-order risk before confirming."
        )
        proposal = create_proposal(
            {
                "pair": request.symbol,
                "explanation": explanation,
                "entry": setup.entry,
                "stop": setup.stop,
                "target": setup.target,
                "risk_r": rr,
                "win_rate_pct": best_metrics["win_rate_pct"],
                "apr_estimate_pct": best_metrics["apr_estimate_pct"],
                "backtest_trades": best_metrics["trades"],
                "backtest": backtest,
                "mode": "paper",
            }
        )
        proposal["required_review"] = [
            "Verify the weekly box breakout and 4h confirmation.",
            "Verify entry, stop, target, exact R/R, win rate, and sample size.",
            "Confirm the minimum-order loss fits the $20 account risk cap.",
        ]
        return {"status": "proposal_ready", "proposal": proposal}
    finally:
        client.close()


@app.post("/api/paper/proposals/{proposal_id}/execute")
async def execute_paper_proposal(proposal_id: str) -> dict:
    """Execute only a previously confirmed proposal in the paper broker."""
    from .approval import PROPOSALS

    proposal = PROPOSALS.get(proposal_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Unknown trade proposal.")
    if proposal["status"] != "confirmed_for_paper_only":
        raise HTTPException(status_code=409, detail="Proposal must be confirmed first.")
    try:
        execution = paper_broker.execute_confirmed_proposal(proposal)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    proposal["status"] = "paper_executed"
    proposal["executed_at"] = datetime.now(timezone.utc).isoformat()
    return {
        "status": "paper_order_filled",
        "proposal": proposal,
        "execution": execution,
        "account": paper_broker.account(),
        "message": "Paper order filled and persisted. No live exchange order was sent.",
    }


@app.get("/api/paper/account")
async def paper_account() -> dict:
    return paper_broker.account()


@app.get("/api/paper/positions")
async def paper_positions() -> dict:
    return {"positions": paper_broker.positions()}


@app.get("/api/paper/orders")
async def paper_orders() -> dict:
    return {"orders": paper_broker.orders()}


@app.get("/api/paper/events")
async def paper_events() -> dict:
    return {"events": paper_broker.events()}


class MarkPriceRequest(BaseModel):
    pair: str = "BTC-USDT"
    price: float = Field(gt=0)


@app.post("/api/paper/mark")
async def mark_paper_price(request: MarkPriceRequest) -> dict:
    closed = paper_broker.mark_price(request.pair, request.price)
    return {"closed": closed, "account": paper_broker.account(), "positions": paper_broker.positions()}


@app.post("/api/research/backtest")
async def backtest(request: BacktestRequest) -> dict:
    """Calibrate bounded parameters and report historical metrics."""
    return calibrate_strategy(request.candles, risk_pct=request.risk_pct)


@app.get("/api/freqtrade/status")
async def freqtrade_status() -> dict:
    """Read-only status probe for a local Freqtrade dry-run instance."""
    try:
        async with httpx.AsyncClient(
            timeout=8,
            auth=(settings.freqtrade_username, settings.freqtrade_password),
        ) as client:
            response = await client.get(f"{settings.freqtrade_base_url.rstrip('/')}/api/v1/status")
            response.raise_for_status()
    except httpx.HTTPError:
        return {"connected": False, "mode": "paper", "trades": []}
    return {"connected": True, "mode": "paper", "trades": response.json()}
