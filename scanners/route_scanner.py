from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from chains.base import ChainDefinition
from config import AppConfig
from models import PoolData, RouteCandidate, RouteStep
from scanners.pool_scanner import PoolScanner
from utils.chain_tokens import canonical_pair_key


@dataclass(frozen=True)
class ScanResult:
    chain: ChainDefinition
    candidates: list[RouteCandidate]
    raw: dict[str, Any]


class RouteScanner:
    def __init__(self, settings: AppConfig, pool_scanner: PoolScanner | None = None) -> None:
        self.settings = settings
        self.pool_scanner = pool_scanner or PoolScanner(settings)

    def scan(self, chain: ChainDefinition, start_amount_usd: float, logger) -> ScanResult:
        pool_result = self.pool_scanner.fetch_chain_pools(chain, logger)
        pools = pool_result.pools
        candidates: list[RouteCandidate] = []
        candidates.extend(self._scan_dex_to_dex(chain, start_amount_usd, pools))
        candidates.extend(self._scan_triangular(chain, start_amount_usd, pools))
        return ScanResult(chain=chain, candidates=candidates, raw={"candidate_count": len(candidates), "pool_result": pool_result.raw})

    def _scan_dex_to_dex(self, chain: ChainDefinition, start_amount_usd: float, pools: list[PoolData]) -> list[RouteCandidate]:
        grouped = self._stable_quoted_groups(chain, pools)
        candidates: list[RouteCandidate] = []

        for pair_key, pair_pools in grouped.items():
            if len(pair_pools) < 2:
                continue

            buy_pool = min(pair_pools, key=lambda pool: pool.price_usd)
            sell_pool = max(pair_pools, key=lambda pool: pool.price_usd)
            if buy_pool.pair_address == sell_pool.pair_address:
                continue

            route = [
                RouteStep(
                    type="swap",
                    from_token=chain.stable_symbol,
                    to_token=buy_pool.base_symbol,
                    dex=buy_pool.dex,
                    pool=buy_pool.pair_address,
                    input_price_usd=1.0,
                    output_price_usd=buy_pool.price_usd,
                ),
                RouteStep(
                    type="swap",
                    from_token=buy_pool.base_symbol,
                    to_token=chain.stable_symbol,
                    dex=sell_pool.dex,
                    pool=sell_pool.pair_address,
                    input_price_usd=sell_pool.price_usd,
                    output_price_usd=1.0,
                ),
            ]

            gross_edge_pct = ((sell_pool.price_usd - buy_pool.price_usd) / buy_pool.price_usd) * 100
            candidates.append(
                RouteCandidate(
                    chain_id=chain.chain_id,
                    chain=chain.slug,
                    strategy_type="DEX x DEX",
                    route=route,
                    amount_in_usd=start_amount_usd,
                    estimated_gross_edge_pct=round(gross_edge_pct, 4),
                    buy_pool=buy_pool,
                    sell_pool=sell_pool,
                    path_pools=(buy_pool, sell_pool),
                    real_data_confirmed=True,
                    metadata={"pair_key": pair_key},
                )
            )

        return candidates

    def _scan_triangular(self, chain: ChainDefinition, start_amount_usd: float, pools: list[PoolData]) -> list[RouteCandidate]:
        stable_prices = self._stable_reference_prices(chain, pools)
        cross_pairs = self._cross_pair_pools(chain, pools)
        route_candidates: list[RouteCandidate] = []

        tokens = list(stable_prices.keys())
        for token_a in tokens:
            if token_a == chain.stable_symbol:
                continue
            for token_b in tokens:
                if token_b == token_a or token_b == chain.stable_symbol:
                    continue

                cross_key = canonical_pair_key(token_a, token_b)
                cross_pool = cross_pairs.get(cross_key)
                if cross_pool is None:
                    continue

                pool_a = stable_prices.get(token_a)
                pool_b = stable_prices.get(token_b)
                if pool_a is None or pool_b is None:
                    continue

                route = [
                    RouteStep(
                        type="swap",
                        from_token=chain.stable_symbol,
                        to_token=token_a,
                        dex=pool_a.dex,
                        pool=pool_a.pair_address,
                        input_price_usd=1.0,
                        output_price_usd=pool_a.price_usd,
                    ),
                    RouteStep(
                        type="swap",
                        from_token=token_a,
                        to_token=token_b,
                        dex=cross_pool.dex,
                        pool=cross_pool.pair_address,
                        input_price_usd=pool_a.price_usd,
                        output_price_usd=pool_b.price_usd,
                    ),
                    RouteStep(
                        type="swap",
                        from_token=token_b,
                        to_token=chain.stable_symbol,
                        dex=pool_b.dex,
                        pool=pool_b.pair_address,
                        input_price_usd=pool_b.price_usd,
                        output_price_usd=1.0,
                    ),
                ]

                gross_edge_pct = self._route_edge_pct(route)
                route_candidates.append(
                    RouteCandidate(
                        chain_id=chain.chain_id,
                        chain=chain.slug,
                        strategy_type="Triangular",
                        route=route,
                        amount_in_usd=start_amount_usd,
                        estimated_gross_edge_pct=round(gross_edge_pct, 4),
                        buy_pool=pool_a,
                        sell_pool=pool_b,
                        path_pools=(pool_a, cross_pool, pool_b),
                        real_data_confirmed=True,
                        metadata={"token_a": token_a, "token_b": token_b, "cross_pair_key": cross_key},
                    )
                )

        return route_candidates

    def _stable_quoted_groups(self, chain: ChainDefinition, pools: list[PoolData]) -> dict[str, list[PoolData]]:
        grouped: dict[str, list[PoolData]] = {}
        for pool in pools:
            if pool.quote_symbol != chain.stable_symbol:
                continue
            if pool.base_symbol == chain.stable_symbol:
                continue
            if not chain.is_supported_token(pool.base_symbol):
                continue
            grouped.setdefault(canonical_pair_key(pool.base_symbol, pool.quote_symbol), []).append(pool)
        return grouped

    def _stable_reference_prices(self, chain: ChainDefinition, pools: list[PoolData]) -> dict[str, PoolData]:
        selected: dict[str, PoolData] = {}
        for pool in pools:
            if pool.quote_symbol != chain.stable_symbol:
                continue
            if pool.base_symbol == chain.stable_symbol:
                continue
            if not chain.is_supported_token(pool.base_symbol):
                continue
            current = selected.get(pool.base_symbol)
            if current is None or pool.liquidity_usd > current.liquidity_usd:
                selected[pool.base_symbol] = pool
        return selected

    def _cross_pair_pools(self, chain: ChainDefinition, pools: list[PoolData]) -> dict[str, PoolData]:
        selected: dict[str, PoolData] = {}
        for pool in pools:
            if pool.quote_symbol == chain.stable_symbol:
                continue
            if pool.base_symbol == chain.stable_symbol or pool.quote_symbol == chain.stable_symbol:
                continue
            if not chain.is_supported_token(pool.base_symbol):
                continue
            if not chain.is_supported_token(pool.quote_symbol):
                continue
            pair_key = canonical_pair_key(pool.base_symbol, pool.quote_symbol)
            current = selected.get(pair_key)
            if current is None or pool.liquidity_usd > current.liquidity_usd:
                selected[pair_key] = pool
        return selected

    def _route_edge_pct(self, route: list[RouteStep]) -> float:
        if not route:
            return -100.0
        amount = 1.0
        for step in route:
            if not step.input_price_usd or not step.output_price_usd or step.input_price_usd <= 0 or step.output_price_usd <= 0:
                return -100.0
            amount = amount * (step.input_price_usd / step.output_price_usd)
        return (amount - 1.0) * 100
