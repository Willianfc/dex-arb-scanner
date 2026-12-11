from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class PoolData:
    source: str
    chain: str
    dex: str
    pair_address: str
    base_symbol: str
    base_address: str | None
    quote_symbol: str
    quote_address: str | None
    price_usd: float
    liquidity_usd: float
    volume_24h_usd: float
    txns_24h: int
    price_change_24h_pct: float
    raw_json: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "chain": self.chain,
            "dex": self.dex,
            "pair_address": self.pair_address,
            "base_symbol": self.base_symbol,
            "base_address": self.base_address,
            "quote_symbol": self.quote_symbol,
            "quote_address": self.quote_address,
            "price_usd": self.price_usd,
            "liquidity_usd": self.liquidity_usd,
            "volume_24h_usd": self.volume_24h_usd,
            "txns_24h": self.txns_24h,
            "price_change_24h_pct": self.price_change_24h_pct,
            "raw_json": self.raw_json,
        }


@dataclass(frozen=True)
class RouteStep:
    type: str
    from_token: str
    to_token: str
    dex: str | None = None
    pool: str | None = None
    input_price_usd: float | None = None
    output_price_usd: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "from_token": self.from_token,
            "to_token": self.to_token,
            "dex": self.dex,
            "pool": self.pool,
            "input_price_usd": self.input_price_usd,
            "output_price_usd": self.output_price_usd,
        }


@dataclass(frozen=True)
class RouteCandidate:
    chain_id: int
    chain: str
    strategy_type: str
    route: list[RouteStep]
    amount_in_usd: float
    estimated_gross_edge_pct: float
    buy_pool: PoolData | None = None
    sell_pool: PoolData | None = None
    path_pools: tuple[PoolData, ...] = field(default_factory=tuple)
    real_data_confirmed: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def route_string(self) -> str:
        if not self.route:
            return ""
        tokens = [self.route[0].from_token]
        for step in self.route:
            tokens.append(step.to_token)
        return " -> ".join(tokens)

    def to_dict(self) -> dict[str, Any]:
        return {
            "chain_id": self.chain_id,
            "chain": self.chain,
            "strategy_type": self.strategy_type,
            "route": [step.to_dict() for step in self.route],
            "route_string": self.route_string(),
            "amount_in_usd": self.amount_in_usd,
            "estimated_gross_edge_pct": self.estimated_gross_edge_pct,
            "buy_pool": self.buy_pool.to_dict() if self.buy_pool else None,
            "sell_pool": self.sell_pool.to_dict() if self.sell_pool else None,
            "path_pools": [pool.to_dict() for pool in self.path_pools],
            "real_data_confirmed": self.real_data_confirmed,
            "metadata": self.metadata,
        }


@dataclass
class Opportunity:
    created_at: str
    chain_id: int
    chain: str
    strategy_type: str
    route: str
    data_source_buy: str
    data_source_sell: str
    buy_dex: str
    sell_dex: str
    buy_pool_address: str
    sell_pool_address: str
    buy_price_usd: float
    sell_price_usd: float
    real_data_confirmed: bool
    amount_in_usd: float
    amount_out_usd: float
    gross_profit_usd: float
    gross_profit_pct: float
    estimated_gas_usd: float
    estimated_slippage_usd: float
    net_profit_usd: float
    net_profit_pct: float
    status: str
    reason: str
    raw_json: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "created_at": self.created_at,
            "chain_id": self.chain_id,
            "chain": self.chain,
            "strategy_type": self.strategy_type,
            "route": self.route,
            "data_source_buy": self.data_source_buy,
            "data_source_sell": self.data_source_sell,
            "buy_dex": self.buy_dex,
            "sell_dex": self.sell_dex,
            "buy_pool_address": self.buy_pool_address,
            "sell_pool_address": self.sell_pool_address,
            "buy_price_usd": self.buy_price_usd,
            "sell_price_usd": self.sell_price_usd,
            "real_data_confirmed": self.real_data_confirmed,
            "amount_in_usd": self.amount_in_usd,
            "amount_out_usd": self.amount_out_usd,
            "gross_profit_usd": self.gross_profit_usd,
            "gross_profit_pct": self.gross_profit_pct,
            "estimated_gas_usd": self.estimated_gas_usd,
            "estimated_slippage_usd": self.estimated_slippage_usd,
            "net_profit_usd": self.net_profit_usd,
            "net_profit_pct": self.net_profit_pct,
            "status": self.status,
            "reason": self.reason,
            "raw_json": self.raw_json,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Opportunity":
        return cls(
            created_at=payload.get("created_at", utc_now_iso()),
            chain_id=int(payload.get("chain_id", 0)),
            chain=payload.get("chain", ""),
            strategy_type=payload.get("strategy_type", ""),
            route=payload.get("route", ""),
            data_source_buy=payload.get("data_source_buy", ""),
            data_source_sell=payload.get("data_source_sell", ""),
            buy_dex=payload.get("buy_dex", ""),
            sell_dex=payload.get("sell_dex", ""),
            buy_pool_address=payload.get("buy_pool_address", ""),
            sell_pool_address=payload.get("sell_pool_address", ""),
            buy_price_usd=float(payload.get("buy_price_usd", 0.0)),
            sell_price_usd=float(payload.get("sell_price_usd", 0.0)),
            real_data_confirmed=bool(payload.get("real_data_confirmed", False)),
            amount_in_usd=float(payload.get("amount_in_usd", 0.0)),
            amount_out_usd=float(payload.get("amount_out_usd", 0.0)),
            gross_profit_usd=float(payload.get("gross_profit_usd", 0.0)),
            gross_profit_pct=float(payload.get("gross_profit_pct", 0.0)),
            estimated_gas_usd=float(payload.get("estimated_gas_usd", 0.0)),
            estimated_slippage_usd=float(payload.get("estimated_slippage_usd", 0.0)),
            net_profit_usd=float(payload.get("net_profit_usd", 0.0)),
            net_profit_pct=float(payload.get("net_profit_pct", 0.0)),
            status=payload.get("status", "REJECTED"),
            reason=payload.get("reason", ""),
            raw_json=payload.get("raw_json", {}) or {},
        )

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> "Opportunity":
        return cls.from_dict(row)
