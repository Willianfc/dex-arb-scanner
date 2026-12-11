from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from config import AppConfig


@dataclass(frozen=True)
class ChainDefinition:
    name: str
    slug: str
    chain_id: int
    enabled: bool
    rpc_url: str | None
    native_symbol: str
    stable_symbol: str
    dexes: tuple[str, ...]
    token_addresses: dict[str, str | None] = field(default_factory=dict)
    token_decimals: dict[str, int] = field(default_factory=dict)
    gas_baseline_usd: float = 0.05

    def route_tokens(self) -> tuple[str, ...]:
        ordered: list[str] = [self.stable_symbol]
        for symbol in self.token_addresses.keys():
            if symbol not in ordered:
                ordered.append(symbol)
        return tuple(ordered)

    def volatile_tokens(self) -> tuple[str, ...]:
        return tuple(symbol for symbol in self.route_tokens() if symbol != self.stable_symbol)

    def address_for(self, symbol: str) -> str | None:
        return self.token_addresses.get(symbol)

    def has_rpc(self) -> bool:
        return bool(self.rpc_url)

    def is_supported_token(self, symbol: str) -> bool:
        return symbol in self.token_addresses and self.token_addresses[symbol] is not None

    def decimals_for(self, symbol: str) -> int | None:
        return self.token_decimals.get(symbol)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "slug": self.slug,
            "chain_id": self.chain_id,
            "enabled": self.enabled,
            "rpc_url": self.rpc_url,
            "native_symbol": self.native_symbol,
            "stable_symbol": self.stable_symbol,
            "dexes": list(self.dexes),
            "token_addresses": self.token_addresses,
            "token_decimals": self.token_decimals,
            "gas_baseline_usd": self.gas_baseline_usd,
        }


def build_base_chain(settings: AppConfig) -> ChainDefinition:
    return ChainDefinition(
        name="Base",
        slug="base",
        chain_id=8453,
        enabled=settings.enable_base,
        rpc_url=settings.rpc_base or None,
        native_symbol="ETH",
        stable_symbol="USDC",
        dexes=("Aerodrome", "Uniswap", "SushiSwap"),
        token_addresses={
            "USDC": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
            "WETH": "0x4200000000000000000000000000000000000006",
            "cbETH": "0x2aE3F1Ec7f1f5012cFEab0185bFC7Aa3CF0DEC22",
            "wstETH": "0xc1CBa3fCea344f92D9239c08C0568f6F2F0ee452",
            "DAI": "0x50c5725949a6f0c72e6c4a641f24049a917db0cb",
        },
        token_decimals={"USDC": 6, "WETH": 18, "cbETH": 18, "wstETH": 18, "DAI": 18},
        gas_baseline_usd=0.05,
    )


def build_polygon_chain(settings: AppConfig) -> ChainDefinition:
    return ChainDefinition(
        name="Polygon",
        slug="polygon",
        chain_id=137,
        enabled=settings.enable_polygon,
        rpc_url=settings.rpc_polygon or None,
        native_symbol="MATIC",
        stable_symbol="USDC",
        dexes=("QuickSwap", "Uniswap", "SushiSwap"),
        token_addresses={
            "USDC": "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174",
            "WETH": "0x7ceB23fD6bC0adD59E62ac25578270cFf1b9f619",
            "WMATIC": "0x0d500B1d8E8eA9d4bE6b9b7C84d2a9e2c39f3c5A",
            "WBTC": "0x1BFD67037B42Cf73acF2047067bd4F2C47D9BfD6",
            "DAI": "0x8f3Cf7ad23Cd3CaDbD9735AFf958023239c6A063",
            "QUICK": "0xB5C064F955D8e7F38fE0460C556a72987494eE17",
            "USDT": "0xc2132D05D31c914a87C6611C10748AaB04B58e8F",
        },
        token_decimals={"USDC": 6, "WETH": 18, "WMATIC": 18, "WBTC": 8, "DAI": 18, "QUICK": 18, "USDT": 6},
        gas_baseline_usd=0.04,
    )


def build_optimism_chain(settings: AppConfig) -> ChainDefinition:
    return ChainDefinition(
        name="Optimism",
        slug="optimism",
        chain_id=10,
        enabled=settings.enable_optimism,
        rpc_url=settings.rpc_optimism or None,
        native_symbol="ETH",
        stable_symbol="USDC",
        dexes=("Velodrome", "Uniswap", "SushiSwap"),
        token_addresses={
            "USDC": "0x7F5c764cBc14f9669B88837ca1490cCa17c31607",
            "WETH": "0x4200000000000000000000000000000000000006",
            "OP": None,
        },
        token_decimals={"USDC": 6, "WETH": 18, "OP": 18},
        gas_baseline_usd=0.04,
    )


def build_ethereum_chain(settings: AppConfig) -> ChainDefinition:
    return ChainDefinition(
        name="Ethereum",
        slug="ethereum",
        chain_id=1,
        enabled=settings.enable_ethereum,
        rpc_url=settings.rpc_ethereum or None,
        native_symbol="ETH",
        stable_symbol="USDC",
        dexes=("Uniswap", "SushiSwap", "Curve"),
        token_addresses={
            "USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
            "WETH": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
            "DAI": "0x6B175474E89094C44Da98b954EedeAC495271d0F",
        },
        token_decimals={"USDC": 6, "WETH": 18, "DAI": 18},
        gas_baseline_usd=0.25,
    )
