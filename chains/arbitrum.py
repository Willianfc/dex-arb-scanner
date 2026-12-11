from __future__ import annotations

from config import AppConfig

from .base import ChainDefinition


def build_arbitrum_chain(settings: AppConfig) -> ChainDefinition:
    return ChainDefinition(
        name="Arbitrum",
        slug="arbitrum",
        chain_id=42161,
        enabled=settings.enable_arbitrum,
        rpc_url=settings.rpc_arbitrum or None,
        native_symbol="ETH",
        stable_symbol="USDC",
        dexes=("Camelot", "Uniswap", "SushiSwap"),
        token_addresses={
            "USDC": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
            "WETH": "0x82af49447d8a07e3bd95bd0d56f35241523fbab1",
            "ARB": "0x912CE59144191C1204E64559FE8253a0e49E6548",
            "WBTC": "0x2f2a2543b76a4166549f7aab2e75bef0aefc5b0f",
            "GMX": "0xfc5a1a6eb076a2c7ad06ed22c90d7e710e35ad0a",
            "LINK": "0xf97f4df75117a78c1a5a0dbb814af92458539fb4",
            "USDT": "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9",
        },
        token_decimals={"USDC": 6, "WETH": 18, "ARB": 18, "WBTC": 8, "GMX": 18, "LINK": 18, "USDT": 6},
        gas_baseline_usd=0.08,
    )
