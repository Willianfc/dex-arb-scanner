from __future__ import annotations

from config import AppConfig

from .base import ChainDefinition


def build_bsc_chain(settings: AppConfig) -> ChainDefinition:
    return ChainDefinition(
        name="BSC",
        slug="bsc",
        chain_id=56,
        enabled=settings.enable_bsc,
        rpc_url=settings.rpc_bsc or None,
        native_symbol="BNB",
        stable_symbol="USDT",
        dexes=("PancakeSwap", "BiSwap", "ApeSwap"),
        token_addresses={
            "USDT": "0x55d398326f99059fF775485246999027B3197955",
            "WBNB": "0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c",
            "BTCB": "0x7130D2A12B9BCBFAE4F2634D864A1Ee1Ce3Ead9c",
            "ETH": "0x2170Ed0880ac9A755fd29B2688956BD959F933F8",
            "CAKE": "0x0e09Fabb73Bd3Ade0A17ECC321fD13a19e81cE82",
            "USDC": "0x8AC76a51CC950D9822D68B83Fe1Ad97B32Cd580d",
        },
        token_decimals={"USDT": 18, "WBNB": 18, "BTCB": 18, "ETH": 18, "CAKE": 18, "USDC": 18},
        gas_baseline_usd=0.03,
    )
