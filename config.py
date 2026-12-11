from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class AppConfig:
    loop_seconds: int
    start_amount_usd: float
    min_net_profit_usd: float
    min_net_profit_pct: float
    max_slippage_pct: float
    max_gas_cost_usd: float
    min_liquidity_usd: float
    min_volume_24h_usd: float
    min_txns_24h: int
    enable_base: bool
    enable_arbitrum: bool
    enable_bsc: bool
    enable_polygon: bool
    enable_optimism: bool
    enable_ethereum: bool
    dexscreener_enabled: bool
    geckoterminal_enabled: bool
    zerox_enabled: bool
    oneinch_enabled: bool
    zerox_api_key: str | None
    oneinch_api_key: str | None
    rpc_base: str | None
    rpc_arbitrum: str | None
    rpc_bsc: str | None
    rpc_polygon: str | None
    rpc_optimism: str | None
    rpc_ethereum: str | None
    telegram_bot_token: str | None
    telegram_chat_id: str | None
    real_execution_enabled: bool
    execution_wallet_address: str | None
    execution_private_key: str | None
    execution_slippage_pct: float
    execution_tx_timeout_seconds: int
    dashboard_host: str
    dashboard_port: int
    dashboard_refresh_seconds: int
    dry_run: bool
    log_level: str

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def real_pool_sources_enabled(self) -> bool:
        return self.dexscreener_enabled or self.geckoterminal_enabled


def _env_str(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name, default)
    if value is None:
        return None
    value = value.strip()
    return value or None


def _env_bool(name: str, default: bool) -> bool:
    value = _env_str(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = _env_str(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    value = _env_str(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def load_settings() -> AppConfig:
    load_dotenv()

    return AppConfig(
        loop_seconds=max(1, _env_int("LOOP_SECONDS", 30)),
        start_amount_usd=max(0.01, _env_float("START_AMOUNT_USD", 30.0)),
        min_net_profit_usd=max(0.0, _env_float("MIN_NET_PROFIT_USD", 0.0)),
        min_net_profit_pct=max(0.0, _env_float("MIN_NET_PROFIT_PCT", 0.0)),
        max_slippage_pct=max(0.0, _env_float("MAX_SLIPPAGE_PCT", 0.5)),
        max_gas_cost_usd=max(0.0, _env_float("MAX_GAS_COST_USD", 0.20)),
        min_liquidity_usd=max(0.0, _env_float("MIN_LIQUIDITY_USD", 50_000.0)),
        min_volume_24h_usd=max(0.0, _env_float("MIN_VOLUME_24H_USD", 10_000.0)),
        min_txns_24h=max(0, _env_int("MIN_TXNS_24H", 20)),
        enable_base=_env_bool("ENABLE_BASE", True),
        enable_arbitrum=_env_bool("ENABLE_ARBITRUM", True),
        enable_bsc=_env_bool("ENABLE_BSC", True),
        enable_polygon=_env_bool("ENABLE_POLYGON", True),
        enable_optimism=_env_bool("ENABLE_OPTIMISM", True),
        enable_ethereum=_env_bool("ENABLE_ETHEREUM", False),
        dexscreener_enabled=_env_bool("DEXSCREENER_ENABLED", True),
        geckoterminal_enabled=_env_bool("GECKOTERMINAL_ENABLED", True),
        zerox_enabled=_env_bool("ZEROX_ENABLED", True),
        oneinch_enabled=_env_bool("ONEINCH_ENABLED", False),
        zerox_api_key=_env_str("ZEROX_API_KEY"),
        oneinch_api_key=_env_str("ONEINCH_API_KEY"),
        rpc_base=_env_str("RPC_BASE"),
        rpc_arbitrum=_env_str("RPC_ARBITRUM"),
        rpc_bsc=_env_str("RPC_BSC"),
        rpc_polygon=_env_str("RPC_POLYGON"),
        rpc_optimism=_env_str("RPC_OPTIMISM"),
        rpc_ethereum=_env_str("RPC_ETHEREUM"),
        telegram_bot_token=_env_str("TELEGRAM_BOT_TOKEN"),
        telegram_chat_id=_env_str("TELEGRAM_CHAT_ID"),
        real_execution_enabled=_env_bool("REAL_EXECUTION_ENABLED", False),
        execution_wallet_address=_env_str("EXECUTION_WALLET_ADDRESS"),
        execution_private_key=_env_str("EXECUTION_PRIVATE_KEY"),
        execution_slippage_pct=max(0.0, _env_float("EXECUTION_SLIPPAGE_PCT", 0.5)),
        execution_tx_timeout_seconds=max(30, _env_int("EXECUTION_TX_TIMEOUT_SECONDS", 300)),
        dashboard_host=_env_str("DASHBOARD_HOST", "0.0.0.0") or "0.0.0.0",
        dashboard_port=max(1, _env_int("DASHBOARD_PORT", 5055)),
        dashboard_refresh_seconds=max(1, _env_int("DASHBOARD_REFRESH_SECONDS", 10)),
        dry_run=_env_bool("DRY_RUN", True),
        log_level=_env_str("LOG_LEVEL", "INFO") or "INFO",
    )


def validate_settings(settings: AppConfig) -> list[str]:
    messages: list[str] = []
    if not settings.real_pool_sources_enabled:
        messages.append("No real pool sources available: enable at least one of DEXSCREENER_ENABLED or GECKOTERMINAL_ENABLED.")
    if settings.zerox_enabled and not settings.zerox_api_key:
        messages.append("ZEROX_ENABLED=true without ZEROX_API_KEY; 0x quote requests may be limited or unavailable.")
    if settings.oneinch_enabled and not settings.oneinch_api_key:
        messages.append("ONEINCH_ENABLED=true without ONEINCH_API_KEY; 1inch quote requests may be limited or unavailable.")
    if settings.real_execution_enabled:
        if settings.dry_run:
            messages.append("REAL_EXECUTION_ENABLED=true but DRY_RUN=true; real execution will stay disabled until DRY_RUN=false.")
        if not settings.zerox_enabled:
            messages.append("REAL_EXECUTION_ENABLED=true requires ZEROX_ENABLED=true for swap execution.")
        if not settings.enable_arbitrum:
            messages.append("REAL_EXECUTION_ENABLED=true requires ENABLE_ARBITRUM=true for the current executor.")
        if not settings.rpc_arbitrum:
            messages.append("REAL_EXECUTION_ENABLED=true requires RPC_ARBITRUM to be configured.")
        if not settings.execution_wallet_address:
            messages.append("REAL_EXECUTION_ENABLED=true requires EXECUTION_WALLET_ADDRESS.")
        if not settings.execution_private_key:
            messages.append("REAL_EXECUTION_ENABLED=true requires EXECUTION_PRIVATE_KEY.")
    return messages
