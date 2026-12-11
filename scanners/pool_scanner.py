from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from chains.base import ChainDefinition
from config import AppConfig
from connectors.dexscreener_client import DexScreenerClient
from connectors.geckoterminal_client import GeckoTerminalClient
from models import PoolData
from storage import save_scan_error, save_scan_event


PoolQuote = PoolData


@dataclass(frozen=True)
class PoolScanResult:
    pools: list[PoolData]
    raw: dict[str, Any]


class PoolScanner:
    def __init__(self, settings: AppConfig, timeout_seconds: float = 15.0) -> None:
        self.settings = settings
        self.dexscreener_client = DexScreenerClient(timeout_seconds=timeout_seconds)
        self.geckoterminal_client = GeckoTerminalClient(timeout_seconds=timeout_seconds)

    def fetch_chain_pools(self, chain: ChainDefinition, logger) -> PoolScanResult:
        pools: list[PoolData] = []
        events: list[dict[str, Any]] = []

        if self.settings.dexscreener_enabled:
            logger.info("[SCANNER] Fetching real pools from DexScreener")
            try:
                fetched = self.dexscreener_client.fetch_pools(chain.slug)
                save_scan_event("dexscreener", chain.slug, "pool_fetch", f"Fetched {len(fetched)} pools", {"count": len(fetched)})
                pools.extend(fetched)
                events.append({"source": "dexscreener", "count": len(fetched)})
            except Exception as exc:
                logger.error("[ERROR] real data source failed: DexScreener (%s)", exc)
                save_scan_error("dexscreener", chain.slug, str(exc), {})

        if self.settings.geckoterminal_enabled:
            logger.info("[SCANNER] Fetching real pools from GeckoTerminal")
            try:
                fetched = self.geckoterminal_client.fetch_pools(chain.slug)
                save_scan_event("geckoterminal", chain.slug, "pool_fetch", f"Fetched {len(fetched)} pools", {"count": len(fetched)})
                pools.extend(fetched)
                events.append({"source": "geckoterminal", "count": len(fetched)})
            except Exception as exc:
                logger.error("[ERROR] real data source failed: GeckoTerminal (%s)", exc)
                save_scan_error("geckoterminal", chain.slug, str(exc), {})

        normalized = self._filter_and_dedupe(chain, pools)
        return PoolScanResult(pools=normalized, raw={"source_events": events, "raw_count": len(pools), "normalized_count": len(normalized)})

    def _filter_and_dedupe(self, chain: ChainDefinition, pools: list[PoolData]) -> list[PoolData]:
        seen: set[str] = set()
        filtered: list[PoolData] = []
        for pool in pools:
            if pool.chain != chain.slug:
                continue
            if pool.pair_address in seen:
                continue
            if not self._is_supported_pool(chain, pool):
                continue
            seen.add(pool.pair_address)
            filtered.append(pool)
        filtered.sort(key=lambda item: (item.liquidity_usd, item.volume_24h_usd), reverse=True)
        return filtered

    def _is_supported_pool(self, chain: ChainDefinition, pool: PoolData) -> bool:
        if pool.price_usd <= 0:
            return False
        if pool.liquidity_usd < self.settings.min_liquidity_usd:
            return False
        if pool.volume_24h_usd < self.settings.min_volume_24h_usd:
            return False
        if pool.txns_24h < self.settings.min_txns_24h:
            return False
        if not pool.base_address or not pool.quote_address:
            return False
        base_supported = chain.is_supported_token(pool.base_symbol)
        quote_supported = chain.is_supported_token(pool.quote_symbol)
        if pool.base_symbol == chain.stable_symbol:
            return quote_supported
        if pool.quote_symbol == chain.stable_symbol:
            return base_supported
        if not base_supported or not quote_supported:
            return False
        return True
