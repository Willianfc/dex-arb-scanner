from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests

from chains.base import ChainDefinition
from scanners.pool_scanner import PoolScanner, PoolQuote


@dataclass(frozen=True)
class DexPriceSnapshot:
    chain: str
    token: str
    prices: dict[str, float]
    raw: dict[str, Any]


class DexPriceScanner:
    def __init__(self, pool_scanner: PoolScanner | None = None) -> None:
        self.pool_scanner = pool_scanner or PoolScanner()

    def get_token_prices(self, chain: ChainDefinition, token: str) -> DexPriceSnapshot:
        pairs = self.pool_scanner.fetch_pool_quotes(chain, chain.stable_symbol, token)
        prices = {quote.dex: quote.price for quote in pairs if quote.price > 0}
        return DexPriceSnapshot(chain=chain.slug, token=token, prices=prices, raw={"quotes": [q.to_dict() for q in pairs]})
