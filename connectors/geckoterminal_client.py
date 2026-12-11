from __future__ import annotations

from dataclasses import dataclass
from time import time
from typing import Any

import httpx

from models import PoolData

NETWORK_MAP = {
    "base": "base",
    "arbitrum": "arbitrum",
    "bsc": "bnb-chain",
    "polygon": "polygon_pos",
    "optimism": "optimism",
    "ethereum": "eth",
}


@dataclass
class GeckoTerminalClient:
    timeout_seconds: float = 15.0
    rate_limit_cooldown_seconds: float = 60.0

    _cooldowns: dict[str, float] = None

    def __post_init__(self) -> None:
        if self._cooldowns is None:
            self._cooldowns = {}

    def fetch_pools(self, chain_slug: str, limit: int = 50) -> list[PoolData]:
        network = NETWORK_MAP.get(chain_slug)
        if not network:
            return []

        cooldown_until = self._cooldowns.get(network, 0.0)
        if cooldown_until > time():
            return []

        url = f"https://api.geckoterminal.com/api/v2/networks/{network}/pools?page=1"
        try:
            with httpx.Client(timeout=self.timeout_seconds, headers={"accept": "application/json"}) as client:
                response = client.get(url)
                if response.status_code == 404:
                    return []
                if response.status_code == 429:
                    retry_after = self._retry_after_seconds(response)
                    self._cooldowns[network] = time() + retry_after
                    return []
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError):
            raise

        pools: list[PoolData] = []
        for item in payload.get("data", [])[:limit]:
            normalized = self._normalize_pool(item, chain_slug)
            if normalized is not None:
                pools.append(normalized)
        return pools

    def _retry_after_seconds(self, response: httpx.Response) -> float:
        retry_after = response.headers.get("retry-after")
        if retry_after:
            try:
                return max(1.0, float(retry_after))
            except ValueError:
                pass
        return self.rate_limit_cooldown_seconds

    def _normalize_pool(self, item: dict[str, Any], chain_slug: str) -> PoolData | None:
        attributes = item.get("attributes") or {}
        relationships = item.get("relationships") or {}
        base = ((relationships.get("base_token") or {}).get("data") or {})
        quote = ((relationships.get("quote_token") or {}).get("data") or {})

        pair_address = str(item.get("id") or "").split("_")[-1]
        base_symbol = str((base.get("attributes") or {}).get("symbol") or "").strip()
        quote_symbol = str((quote.get("attributes") or {}).get("symbol") or "").strip()
        base_address = str((base.get("attributes") or {}).get("address") or "").strip() or None
        quote_address = str((quote.get("attributes") or {}).get("address") or "").strip() or None
        price_usd = self._safe_float(attributes.get("base_token_price_usd"))
        liquidity_usd = self._safe_float(attributes.get("reserve_in_usd") or (attributes.get("liquidity_usd")))
        volume_24h_usd = self._safe_float((attributes.get("volume_usd") or {}).get("h24") or attributes.get("volume_24h_usd"))
        txns_24h = self._extract_txns(attributes.get("transactions") or {})
        price_change_24h_pct = self._safe_float(((attributes.get("price_change_percentage") or {}).get("h24")))
        dex = str(attributes.get("dex_name") or attributes.get("name") or "geckoterminal")

        if not pair_address or not base_symbol or not quote_symbol or not base_address or not quote_address:
            return None
        if price_usd <= 0 or liquidity_usd <= 0 or volume_24h_usd < 0 or txns_24h < 0:
            return None

        return PoolData(
            source="geckoterminal",
            chain=chain_slug,
            dex=dex,
            pair_address=pair_address,
            base_symbol=base_symbol,
            base_address=base_address,
            quote_symbol=quote_symbol,
            quote_address=quote_address,
            price_usd=price_usd,
            liquidity_usd=liquidity_usd,
            volume_24h_usd=volume_24h_usd,
            txns_24h=txns_24h,
            price_change_24h_pct=price_change_24h_pct,
            raw_json=item,
        )

    def _extract_txns(self, payload: dict[str, Any]) -> int:
        h24 = payload.get("h24") or {}
        buys = int(h24.get("buys") or 0)
        sells = int(h24.get("sells") or 0)
        return buys + sells

    def _safe_float(self, value: Any) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0
