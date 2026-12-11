from __future__ import annotations

from dataclasses import dataclass

from chains.base import ChainDefinition

STABLE_SYMBOLS = {"USDC", "USDT", "DAI", "BUSD", "FDUSD"}


@dataclass(frozen=True)
class TokenPairRef:
    base_symbol: str
    base_address: str | None
    quote_symbol: str
    quote_address: str | None


def is_supported_chain(chain: ChainDefinition) -> bool:
    return chain.slug in {"base", "arbitrum", "bsc", "polygon", "optimism", "ethereum"}


def is_stable_symbol(symbol: str) -> bool:
    return symbol.upper() in STABLE_SYMBOLS


def canonical_pair_key(base_symbol: str, quote_symbol: str) -> str:
    return f"{base_symbol.upper()}/{quote_symbol.upper()}"
