from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProfitSummary:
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
    estimated_slippage_pct: float


def calculate_gross_profit(amount_in_usd: float, amount_out_usd: float) -> tuple[float, float]:
    gross_profit_usd = amount_out_usd - amount_in_usd
    gross_profit_pct = (gross_profit_usd / amount_in_usd) * 100 if amount_in_usd else 0.0
    return gross_profit_usd, gross_profit_pct


def calculate_net_profit(amount_in_usd: float, amount_out_usd: float, estimated_gas_usd: float, estimated_slippage_usd: float) -> tuple[float, float]:
    net_profit_usd = amount_out_usd - amount_in_usd - estimated_gas_usd - estimated_slippage_usd
    net_profit_pct = (net_profit_usd / amount_in_usd) * 100 if amount_in_usd else 0.0
    return net_profit_usd, net_profit_pct


def validate_profit_targets(net_profit_pct: float, min_net_profit_pct: float) -> tuple[bool, str]:
    if net_profit_pct < min_net_profit_pct:
        return False, "lucro líquido abaixo do mínimo"
    return True, "lucro líquido acima do alvo"


def validate_profit_targets_combined(
    net_profit_usd: float,
    net_profit_pct: float,
    min_net_profit_usd: float,
    min_net_profit_pct: float,
) -> tuple[bool, str]:
    min_net_profit_usd = max(0.0, min_net_profit_usd)
    min_net_profit_pct = max(0.0, min_net_profit_pct)

    usd_required = min_net_profit_usd > 0
    pct_required = min_net_profit_pct > 0

    if usd_required and net_profit_usd < min_net_profit_usd:
        return False, "lucro líquido em USD abaixo do mínimo"
    if pct_required and net_profit_pct < min_net_profit_pct:
        return False, "lucro líquido em % abaixo do mínimo"
    if not usd_required and not pct_required:
        return True, "lucro líquido sem mínimo definido"
    return True, "lucro líquido acima do alvo"


def validate_cost_limits(estimated_gas_usd: float, estimated_slippage_pct: float, max_gas_cost_usd: float, max_slippage_pct: float) -> tuple[bool, str]:
    if estimated_gas_usd > max_gas_cost_usd:
        return False, "gas acima do limite"
    if estimated_slippage_pct > max_slippage_pct:
        return False, "slippage acima do limite"
    return True, "custos dentro do limite"


def build_profit_summary(
    amount_in_usd: float,
    amount_out_usd: float,
    estimated_gas_usd: float,
    estimated_slippage_usd: float,
    min_net_profit_usd: float,
    min_net_profit_pct: float,
    max_gas_cost_usd: float,
    max_slippage_pct: float,
) -> ProfitSummary:
    gross_profit_usd, gross_profit_pct = calculate_gross_profit(amount_in_usd, amount_out_usd)
    net_profit_usd, net_profit_pct = calculate_net_profit(amount_in_usd, amount_out_usd, estimated_gas_usd, estimated_slippage_usd)
    profit_ok, profit_reason = validate_profit_targets_combined(net_profit_usd, net_profit_pct, min_net_profit_usd, min_net_profit_pct)
    slippage_pct = (estimated_slippage_usd / amount_in_usd) * 100 if amount_in_usd else 0.0
    costs_ok, cost_reason = validate_cost_limits(estimated_gas_usd, slippage_pct, max_gas_cost_usd, max_slippage_pct)

    if not costs_ok:
        return ProfitSummary(amount_in_usd, amount_out_usd, gross_profit_usd, gross_profit_pct, estimated_gas_usd, estimated_slippage_usd, net_profit_usd, net_profit_pct, "REJECTED", cost_reason, slippage_pct)
    if not profit_ok:
        return ProfitSummary(amount_in_usd, amount_out_usd, gross_profit_usd, gross_profit_pct, estimated_gas_usd, estimated_slippage_usd, net_profit_usd, net_profit_pct, "REJECTED", profit_reason, slippage_pct)
    return ProfitSummary(amount_in_usd, amount_out_usd, gross_profit_usd, gross_profit_pct, estimated_gas_usd, estimated_slippage_usd, net_profit_usd, net_profit_pct, "APPROVED", profit_reason, slippage_pct)
