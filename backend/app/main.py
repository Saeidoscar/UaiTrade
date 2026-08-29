"""Small, paper-first API boundary for the UaiTrade frontend.

This service intentionally exposes research and dry-run controls only. Live
execution should require a separately reviewed approval flow.
"""

from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    uai_mode: Literal["paper", "live"] = "paper"
    uai_model_provider: Literal["ollama"] = "ollama"
    uai_model_name: str = "qwen3:4b"
    ollama_base_url: str = "http://localhost:11434"
    freqtrade_base_url: str = "http://localhost:8080"
    freqtrade_username: str = "uaitrade"
    freqtrade_password: str = "change-me"


settings = Settings()
app = FastAPI(title="UaiTrade API", version="0.1.0")


class AgentRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)


class PaperRunRequest(BaseModel):
    pairs: list[str] = Field(min_length=1, max_length=20)
    strategy: str = Field(min_length=1, max_length=200)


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
    """Create a dry-run intent; this endpoint never enables live trading."""
    return {
        "status": "queued",
        "mode": "paper",
        "pairs": request.pairs,
        "strategy": request.strategy,
        "message": "Paper run queued. No live exchange orders will be sent.",
    }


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
