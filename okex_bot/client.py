"""Minimal OK-EX futures REST client based on the supplied API documentation.

The docs specify x-api-key, x-timestamp, and x-signature headers, but do not
publish the canonical signature string on the referenced page. The default
payload below follows the common timestamp + method + path + body convention.
Keep live orders disabled until the exchange confirms this exact convention.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any

import httpx

from .config import BotConfig


class OkexClient:
    def __init__(self, config: BotConfig):
        self.config = config
        self.config.assert_safe()
        self.http = httpx.Client(timeout=15)

    def close(self) -> None:
        self.http.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        private: bool = False,
    ) -> Any:
        body_text = json.dumps(body, separators=(",", ":")) if body else ""
        headers = {"Content-Type": "application/json"}
        if private:
            if not self.config.api_key or not self.config.api_secret:
                raise RuntimeError("Private API credentials are missing from the environment.")
            timestamp = str(int(time.time() * 1000))
            payload = f"{timestamp}{method.upper()}{path}{body_text}"
            signature = hmac.new(
                self.config.api_secret.encode(),
                payload.encode(),
                hashlib.sha256,
            ).hexdigest()
            headers.update(
                {
                    "x-api-key": self.config.api_key,
                    "x-timestamp": timestamp,
                    "x-signature": signature,
                }
            )
        response = self.http.request(
            method,
            f"{self.config.base_url.rstrip('/')}{path}",
            params=params,
            content=body_text or None,
            headers=headers,
        )
        response.raise_for_status()
        return response.json()

    def health(self) -> Any:
        return self._request("GET", "/fapi/v1/health")

    def candles(self, interval: str, limit: int = 100) -> list[list[Any]]:
        return self._request(
            "GET",
            "/fapi/v1/candle",
            params={"symbol": self.config.symbol, "interval": interval, "limit": limit},
        )

    def ticker(self) -> dict[str, Any]:
        return self._request("GET", f"/fapi/v1/ticker/{self.config.symbol}")

    def symbol_info(self) -> list[dict[str, Any]]:
        return self._request("GET", "/fapi/v1/symbols")

    def funding_rate(self) -> dict[str, Any]:
        return self._request("GET", f"/fapi/v1/funding-rate/{self.config.symbol}")

    def margin_account(self) -> dict[str, Any]:
        return self._request("GET", "/fhapi/v1/margin/account", private=True)

    def open_positions(self) -> list[dict[str, Any]]:
        return self._request("POST", "/fhapi/v1/positions/open", body={}, private=True)

    def set_leverage(self, leverage: int) -> Any:
        if self.config.paper:
            return {"paper": True, "symbol": self.config.symbol, "leverage": leverage}
        return self._request(
            "POST",
            "/fhapi/v1/leverage",
            body={"symbol": self.config.symbol, "leverage": leverage},
            private=True,
        )

    def place_long_limit(
        self, quantity: str, price: str, *, confirmed: bool = False
    ) -> Any:
        if not confirmed:
            raise RuntimeError("Trade proposal must be explicitly confirmed before execution.")
        if self.config.paper:
            return {
                "paper": True,
                "status": "SIMULATED",
                "symbol": self.config.symbol,
                "side": "BUY",
                "type": "LIMIT",
                "qt": quantity,
                "price": price,
            }
        return self._request(
            "POST",
            "/fhapi/v1/order",
            body={
                "symbol": self.config.symbol,
                "side": "BUY",
                "type": "LIMIT",
                "qt": quantity,
                "price": price,
                "timeInForce": "GTC",
                "reduceOnly": False,
                "postOnly": False,
            },
            private=True,
        )
