from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from models import PoolData

STABLE_SYMBOLS = {"USDC", "USDT", "DAI", "BUSD", "FDUSD"}

CHAIN_SLUG_TO_DEXSCREENER = {
    "base": "base",
    "arbitrum": "arbitrum",
    "bsc": "bsc",
    "polygon": "polygon",
    "optimism": "optimism",
    "ethereum": "ethereum",
}


@dataclass
class DexScreenerClient:
    timeout_seconds: float = 15.0

    def fetch_pools(self, chain_slug: str, limit: int = 50) -> list[PoolData]:
        chain_name = CHAIN_SLUG_TO_DEXSCREENER.get(chain_slug)
        if not chain_name:
            return []

        url = f"https://api.dexscreener.com/latest/dex/search?q={chain_name}"
        try:
            with httpx.Client(timeout=self.timeout_seconds, headers={"accept": "application/json"}) as client:
                response = client.get(url)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError):
            raise

        pools: list[PoolData] = []
        for pair in payload.get("pairs", [])[:limit]:
            normalized = self._normalize_pair(pair, chain_slug)
            if normalized is not None:
                pools.append(normalized)
        return pools

    def _normalize_pair(self, pair: dict[str, Any], chain_slug: str) -> PoolData | None:
        if str(pair.get("chainId", "")).lower() != chain_slug.lower():
            return None

        base = pair.get("baseToken") or {}
        quote = pair.get("quoteToken") or {}
        pair_address = str(pair.get("pairAddress") or "").strip()
        base_symbol = str(base.get("symbol") or "").strip()
        quote_symbol = str(quote.get("symbol") or "").strip()
        base_address = str(base.get("address") or "").strip() or None
        quote_address = str(quote.get("address") or "").strip() or None
        price_usd = self._safe_float(pair.get("priceUsd"))
        liquidity_usd = self._safe_float((pair.get("liquidity") or {}).get("usd"))
        volume_24h_usd = self._safe_float((pair.get("volume") or {}).get("h24"))
        txns_24h = self._extract_txns(pair.get("txns") or {})
        price_change_24h_pct = self._safe_float((pair.get("priceChange") or {}).get("h24"))
        dex = str(pair.get("dexId") or "dexscreener")

        if not pair_address or not base_symbol or not quote_symbol or not base_address or not quote_address:
            return None
        if base_symbol.upper() in STABLE_SYMBOLS:
            return None
        if price_usd <= 0 or liquidity_usd <= 0 or volume_24h_usd < 0 or txns_24h < 0:
            return None

        return PoolData(
            source="dexscreener",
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
            raw_json=pair,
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
