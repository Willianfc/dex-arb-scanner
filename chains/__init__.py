from __future__ import annotations

from config import AppConfig

from .arbitrum import build_arbitrum_chain
from .base import ChainDefinition, build_base_chain, build_ethereum_chain, build_optimism_chain, build_polygon_chain
from .bsc import build_bsc_chain


def load_enabled_chains(settings: AppConfig) -> list[ChainDefinition]:
    chains = [
        build_base_chain(settings),
        build_arbitrum_chain(settings),
        build_bsc_chain(settings),
        build_polygon_chain(settings),
        build_optimism_chain(settings),
        build_ethereum_chain(settings),
    ]
    return [chain for chain in chains if chain.enabled]
