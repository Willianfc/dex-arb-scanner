from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


CHAIN_ID_TO_SLUG = {
    1: "ethereum",
    10: "optimism",
    56: "bsc",
    137: "polygon",
    42161: "arbitrum",
    8453: "base",
}


@dataclass(frozen=True)
class SwapQuote:
    source: str
    chain: str
    sell_token: str
    buy_token: str
    sell_amount: int
    buy_amount: int
    estimated_gas: int
    raw_json: dict[str, Any]


class OneInchClient:
    def __init__(self, api_key: str | None = None, timeout_seconds: float = 15.0) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def get_quote(self, chain_id: int, sell_token: str, buy_token: str, sell_amount: int) -> SwapQuote:
        base_url = f"https://api.1inch.dev/swap/v6.0/{chain_id}/quote"
        headers = {"accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        params = {
            "src": sell_token,
            "dst": buy_token,
            "amount": sell_amount,
        }
        with httpx.Client(timeout=self.timeout_seconds, headers=headers) as client:
            response = client.get(base_url, params=params)
            response.raise_for_status()
            payload = response.json()

        return SwapQuote(
            source="1inch",
            chain=CHAIN_ID_TO_SLUG.get(chain_id, str(chain_id)),
            sell_token=sell_token,
            buy_token=buy_token,
            sell_amount=sell_amount,
            buy_amount=int(payload.get("toTokenAmount") or payload.get("buyAmount") or 0),
            estimated_gas=int(payload.get("estimatedGas") or payload.get("gas") or 0),
            raw_json=payload,
        )
