from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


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
    allowance_target: str | None = None
    transaction: dict[str, Any] | None = None


class ZeroXClient:
    def __init__(self, api_key: str | None = None, timeout_seconds: float = 15.0) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def get_quote(self, chain_id: int, sell_token: str, buy_token: str, sell_amount: int) -> SwapQuote:
        url = "https://api.0x.org/swap/allowance-holder/quote"
        headers = {"accept": "application/json", "0x-version": "v2"}
        if self.api_key:
            headers["0x-api-key"] = self.api_key
        params = {
            "chainId": chain_id,
            "sellToken": sell_token,
            "buyToken": buy_token,
            "sellAmount": sell_amount,
        }
        with httpx.Client(timeout=self.timeout_seconds, headers=headers) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()

        allowance_target = (
            payload.get("allowanceTarget")
            or payload.get("allowance_target")
            or ((payload.get("issues") or {}).get("allowance") or {}).get("spender")
        )
        transaction = payload.get("transaction") or {}
        if not transaction and isinstance(payload, dict):
            transaction = {
                key: payload[key]
                for key in ("to", "data", "value", "gas", "gasPrice", "maxFeePerGas", "maxPriorityFeePerGas")
                if key in payload
            }
        quote = payload.get("quote") or payload
        return SwapQuote(
            source="0x",
            chain=str(chain_id),
            sell_token=str(quote.get("sellToken") or sell_token),
            buy_token=str(quote.get("buyToken") or buy_token),
            sell_amount=int(quote.get("sellAmount") or sell_amount),
            buy_amount=int(quote.get("buyAmount") or 0),
            estimated_gas=int((transaction or {}).get("gas") or quote.get("gas") or 0),
            raw_json=payload,
            allowance_target=str(allowance_target) if allowance_target else None,
            transaction=transaction if isinstance(transaction, dict) else {},
        )
