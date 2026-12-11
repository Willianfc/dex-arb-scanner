from __future__ import annotations

import threading

from chains import load_enabled_chains
from config import load_settings, validate_settings
from execution.real_trade_executor import RealTradeExecutor
from models import Opportunity
from scanners.route_scanner import RouteScanner
from simulator.route_simulator import RouteSimulator
from storage import get_recent_errors, get_recent_opportunities, init_db, save_opportunity, save_scan_error
from telegram_alert import TelegramAlertClient
from utils.logger import get_logger


def display_chain_name(chain_slug: str) -> str:
    mapping = {
        "base": "Base",
        "arbitrum": "Arbitrum",
        "bsc": "BSC",
    }
    return mapping.get(chain_slug.lower(), chain_slug.title())


def format_alert(opportunity: Opportunity) -> str:
    execution = opportunity.raw_json.get("execution") if isinstance(opportunity.raw_json, dict) else None
    execution_enabled = bool(execution and execution.get("success"))
    tx_lines: list[str] = []
    if execution_enabled:
        tx_hashes = []
        for leg in execution.get("trade_legs", []):
            tx_hash = leg.get("tx_hash")
            if tx_hash:
                tx_hashes.append(str(tx_hash))
        if tx_hashes:
            tx_lines.append(f"Tx hash: {tx_hashes[0]}")
            if len(tx_hashes) > 1:
                tx_lines.append(f"Legs: {len(tx_hashes)}")
        tx_lines.append(f"Lucro realizado: ${float(execution.get('realized_net_profit_usd') or opportunity.net_profit_usd):.6f}")
        tx_lines.append(f"Gas real: ${float(execution.get('gas_cost_usd') or opportunity.estimated_gas_usd):.6f}")

    return (
        f"🚨 OPORTUNIDADE REAL\n\n"
        f"Rede: {display_chain_name(opportunity.chain)}\n"
        f"Par: {opportunity.route}\n"
        f"Comprar em: {opportunity.buy_dex}\n"
        f"Vender em: {opportunity.sell_dex}\n"
        f"Fonte compra: {opportunity.data_source_buy}\n"
        f"Fonte venda: {opportunity.data_source_sell}\n\n"
        f"Entrada: ${opportunity.amount_in_usd:.2f}\n"
        f"Preço compra: ${opportunity.buy_price_usd:.6f}\n"
        f"Preço venda: ${opportunity.sell_price_usd:.6f}\n"
        f"Spread bruto: {opportunity.gross_profit_pct:.2f}%\n"
        f"Gas estimado: ${opportunity.estimated_gas_usd:.2f}\n"
        f"Slippage estimado: ${opportunity.estimated_slippage_usd:.2f}\n"
        f"Lucro líquido: ${opportunity.net_profit_usd:.2f}\n"
        f"Lucro líquido %: {opportunity.net_profit_pct:.2f}%\n\n"
        f"Status: {opportunity.status}\n"
        f"Motivo: {opportunity.reason}\n\n"
        f"Dados reais: SIM\n"
        f"Execução real: {'SIM' if execution_enabled else 'NÃO'}"
        + ("\n" + "\n".join(tx_lines) if tx_lines else "")
    )


def scan_cycle(logger, chains, route_scanner, simulator, telegram_client, settings, executor: RealTradeExecutor | None = None) -> None:
    logger.info("[SCANNER] buscando oportunidades...")
    approved_found = False
    for chain in chains:
        try:
            scan_result = route_scanner.scan(chain, settings.start_amount_usd, logger)
            for candidate in scan_result.candidates:
                simulation = simulator.simulate(candidate)
                opportunity = simulation.opportunity
                logger.info("[ANALYZER] rota avaliada... chain=%s strategy=%s status=%s net=%.4f usd (%.2f%%)", opportunity.chain, opportunity.strategy_type, opportunity.status, opportunity.net_profit_usd, opportunity.net_profit_pct)

                if opportunity.status == "APPROVED":
                    approved_found = True
                    if executor is not None and settings.real_execution_enabled and not settings.dry_run and chain.slug == "arbitrum":
                        execution_result = executor.execute_candidate(chain, candidate)
                        opportunity.raw_json["execution"] = execution_result.raw_json | {"success": execution_result.success, "message": execution_result.message}
                        if execution_result.success:
                            opportunity.status = "EXECUTED"
                            opportunity.reason = execution_result.message
                            opportunity.estimated_gas_usd = execution_result.gas_cost_usd
                            opportunity.amount_out_usd = opportunity.amount_in_usd + execution_result.gross_profit_usd
                            opportunity.net_profit_usd = execution_result.realized_net_profit_usd
                            opportunity.net_profit_pct = (execution_result.realized_net_profit_usd / opportunity.amount_in_usd) * 100 if opportunity.amount_in_usd else 0.0
                            telegram_client.send_telegram_message(format_alert(opportunity))
                            logger.info("[EXECUTED] trade sent to chain for %s", opportunity.route)
                        else:
                            opportunity.status = "EXECUTION_FAILED"
                            opportunity.reason = execution_result.message
                            telegram_client.send_telegram_message(format_alert(opportunity))
                            logger.warning("[EXECUTION FAILED] %s", execution_result.message)
                    else:
                        telegram_client.send_telegram_message(format_alert(opportunity))
                        logger.info("[APPROVED] oportunidade enviada para Telegram")
                else:
                    logger.info("[REJECTED] %s", opportunity.reason)
                    if opportunity.reason in {"insufficient real data", "gas estimate unavailable", "slippage estimate unavailable"}:
                        logger.info("[REJECTED] insufficient real data")

                save_opportunity(opportunity)
        except Exception as exc:
            logger.exception("[ERROR] erro tratado sem parar o bot: %s", exc)
            save_scan_error("main", chain.slug, str(exc), {"chain": chain.slug})

    if not approved_found:
        logger.info("No approved real opportunities found this cycle")


def main(stop_event: threading.Event | None = None) -> None:
    stop_event = stop_event or threading.Event()
    settings = load_settings()
    logger = get_logger("BOT", settings.log_level)
    init_db()

    validation_messages = validate_settings(settings)
    for message in validation_messages:
        logger.warning(message)
    if not settings.real_pool_sources_enabled:
        raise SystemExit("No real data source available")

    chains = []
    for chain in load_enabled_chains(settings):
        if not chain.stable_symbol:
            logger.warning("[CONFIG] chain %s ignored because stable token is not configured", chain.slug)
            continue
        chains.append(chain)
        logger.info("[CONFIG] tokens enabled for %s: %s", chain.slug, ",".join(chain.route_tokens()))

    if not chains:
        raise SystemExit("No enabled chains available")

    route_scanner = RouteScanner(settings)
    simulator = RouteSimulator(settings)
    telegram_client = TelegramAlertClient(settings)
    executor = RealTradeExecutor(settings) if settings.real_execution_enabled and not settings.dry_run else None

    logger.info("[MODE] REAL DATA ONLY")
    logger.info("[MODE] real execution %s", "enabled" if executor else "disabled")
    logger.info("Chains habilitadas: %s", ", ".join(chain.name for chain in chains) or "nenhuma")

    try:
        while not stop_event.is_set():
            scan_cycle(logger, chains, route_scanner, simulator, telegram_client, settings, executor)
            if stop_event.wait(settings.loop_seconds):
                break
    except KeyboardInterrupt:
        logger.info("[BOT] encerramento solicitado via Ctrl+C")
        stop_event.set()


if __name__ == "__main__":
    main()
