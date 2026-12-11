from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config import AppConfig
from models import Opportunity, PoolData, RouteCandidate, utc_now_iso
from simulator.profit_calculator import ProfitSummary, build_profit_summary


@dataclass(frozen=True)
class SimulationResult:
    opportunity: Opportunity
    summary: ProfitSummary
    raw: dict[str, Any]


class RouteSimulator:
    def __init__(self, settings: AppConfig) -> None:
        self.settings = settings

    def simulate(self, candidate: RouteCandidate) -> SimulationResult:
        amount_out_usd, amount_out_reason = self._estimate_amount_out(candidate)
        if amount_out_usd is None:
            summary = self._rejected_summary(candidate.amount_in_usd, amount_out_reason)
            opportunity = self._build_opportunity(candidate, summary, amount_out_usd=0.0, reason=amount_out_reason)
            return SimulationResult(opportunity=opportunity, summary=summary, raw={"reason": amount_out_reason})

        estimated_gas_usd, gas_reason = self._estimate_gas(candidate)
        if estimated_gas_usd is None:
            summary = self._rejected_summary(candidate.amount_in_usd, gas_reason)
            opportunity = self._build_opportunity(candidate, summary, amount_out_usd=amount_out_usd, reason=gas_reason)
            return SimulationResult(opportunity=opportunity, summary=summary, raw={"reason": gas_reason})

        estimated_slippage_usd, slippage_reason = self._estimate_slippage(candidate)
        if estimated_slippage_usd is None:
            summary = self._rejected_summary(candidate.amount_in_usd, slippage_reason)
            opportunity = self._build_opportunity(candidate, summary, amount_out_usd=amount_out_usd, reason=slippage_reason)
            return SimulationResult(opportunity=opportunity, summary=summary, raw={"reason": slippage_reason})

        summary = build_profit_summary(
            amount_in_usd=candidate.amount_in_usd,
            amount_out_usd=amount_out_usd,
            estimated_gas_usd=estimated_gas_usd,
            estimated_slippage_usd=estimated_slippage_usd,
            min_net_profit_usd=self.settings.min_net_profit_usd,
            min_net_profit_pct=self.settings.min_net_profit_pct,
            max_gas_cost_usd=self.settings.max_gas_cost_usd,
            max_slippage_pct=self.settings.max_slippage_pct,
        )

        opportunity = self._build_opportunity(candidate, summary, amount_out_usd=amount_out_usd, reason=summary.reason)
        return SimulationResult(opportunity=opportunity, summary=summary, raw=opportunity.raw_json)

    def _estimate_gas(self, candidate: RouteCandidate) -> tuple[float | None, str]:
        baseline = self._gas_baseline(candidate.chain)
        if baseline is None:
            return None, "gas estimate unavailable"
        steps = max(1, len(candidate.route))
        estimated = round(baseline * steps, 2)
        return estimated, "gas estimated from chain baseline"

    def _estimate_slippage(self, candidate: RouteCandidate) -> tuple[float | None, str]:
        if not candidate.path_pools:
            return None, "slippage estimate unavailable"
        liquidity = min(pool.liquidity_usd for pool in candidate.path_pools if pool.liquidity_usd > 0)
        if liquidity <= 0:
            return None, "slippage estimate unavailable"
        slippage_pct = min(5.0, (candidate.amount_in_usd / liquidity) * 100)
        estimated = round(candidate.amount_in_usd * (slippage_pct / 100), 2)
        return estimated, "slippage estimated from pool liquidity"

    def _estimate_amount_out(self, candidate: RouteCandidate) -> tuple[float | None, str]:
        if candidate.strategy_type == "DEX x DEX":
            if not candidate.buy_pool or not candidate.sell_pool:
                return None, "insufficient real data"
            buy_price = candidate.buy_pool.price_usd
            sell_price = candidate.sell_pool.price_usd
            if buy_price <= 0 or sell_price <= 0:
                return None, "insufficient real data"
            amount_base = candidate.amount_in_usd / buy_price
            amount_out = amount_base * sell_price
            return round(amount_out, 2), "amount_out estimated from real buy/sell pool prices"

        if candidate.strategy_type == "Triangular":
            return None, "insufficient real data"

        return None, "amount_out estimate unavailable"

    def _gas_baseline(self, chain_slug: str) -> float | None:
        mapping = {
            "base": 0.05,
            "arbitrum": 0.08,
            "bsc": 0.03,
            "polygon": 0.04,
            "optimism": 0.05,
            "ethereum": 0.25,
        }
        return mapping.get(chain_slug)

    def _rejected_summary(self, amount_in_usd: float, reason: str) -> ProfitSummary:
        return ProfitSummary(amount_in_usd, amount_in_usd, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, "REJECTED", reason, 0.0)

    def _build_opportunity(self, candidate: RouteCandidate, summary: ProfitSummary, amount_out_usd: float, reason: str) -> Opportunity:
        buy_pool = candidate.buy_pool or (candidate.path_pools[0] if candidate.path_pools else None)
        sell_pool = candidate.sell_pool or (candidate.path_pools[-1] if candidate.path_pools else None)
        return Opportunity(
            created_at=utc_now_iso(),
            chain_id=candidate.chain_id,
            chain=candidate.chain,
            strategy_type=candidate.strategy_type,
            route=candidate.route_string(),
            data_source_buy=buy_pool.source if buy_pool else "",
            data_source_sell=sell_pool.source if sell_pool else "",
            buy_dex=buy_pool.dex if buy_pool else "",
            sell_dex=sell_pool.dex if sell_pool else "",
            buy_pool_address=buy_pool.pair_address if buy_pool else "",
            sell_pool_address=sell_pool.pair_address if sell_pool else "",
            buy_price_usd=buy_pool.price_usd if buy_pool else 0.0,
            sell_price_usd=sell_pool.price_usd if sell_pool else 0.0,
            real_data_confirmed=candidate.real_data_confirmed,
            amount_in_usd=summary.amount_in_usd,
            amount_out_usd=amount_out_usd,
            gross_profit_usd=summary.gross_profit_usd,
            gross_profit_pct=summary.gross_profit_pct,
            estimated_gas_usd=summary.estimated_gas_usd,
            estimated_slippage_usd=summary.estimated_slippage_usd,
            net_profit_usd=summary.net_profit_usd,
            net_profit_pct=summary.net_profit_pct,
            status=summary.status,
            reason=reason,
            raw_json={"candidate": candidate.to_dict(), "summary": summary.__dict__},
        )
