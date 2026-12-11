from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from eth_account import Account
from hexbytes import HexBytes
from web3 import Web3

from chains.base import ChainDefinition
from config import AppConfig
from connectors.zerox_client import SwapQuote, ZeroXClient
from models import RouteCandidate

ERC20_ABI: tuple[dict[str, Any], ...] = (
    {
        "constant": True,
        "inputs": [{"name": "owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [
            {"name": "owner", "type": "address"},
            {"name": "spender", "type": "address"},
        ],
        "name": "allowance",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "constant": False,
        "inputs": [
            {"name": "spender", "type": "address"},
            {"name": "amount", "type": "uint256"},
        ],
        "name": "approve",
        "outputs": [{"name": "", "type": "bool"}],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "stateMutability": "view",
        "type": "function",
    },
)

MAX_UINT256 = (1 << 256) - 1


@dataclass
class TradeLegResult:
    sell_token: str
    buy_token: str
    sell_amount_units: int
    buy_amount_units: int
    tx_hash: str
    gas_used: int
    gas_cost_native_wei: int
    approval_tx_hash: str | None = None
    allowance_target: str | None = None
    quote: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExecutionResult:
    success: bool
    chain: str
    route: str
    start_token: str
    end_token: str
    start_balance_units: int
    end_balance_units: int
    gross_profit_usd: float
    gas_cost_usd: float
    realized_net_profit_usd: float
    trade_legs: list[TradeLegResult]
    message: str
    raw_json: dict[str, Any] = field(default_factory=dict)


class RealTradeExecutor:
    def __init__(self, settings: AppConfig, zero_x_client: ZeroXClient | None = None) -> None:
        self.settings = settings
        self.zero_x_client = zero_x_client or ZeroXClient(settings.zerox_api_key)
        self._web3_cache: dict[str, Web3] = {}

    def can_execute(self, chain: ChainDefinition) -> tuple[bool, str]:
        if not self.settings.real_execution_enabled:
            return False, "real execution disabled"
        if self.settings.dry_run:
            return False, "dry run enabled"
        if chain.slug != "arbitrum":
            return False, "real executor currently supports Arbitrum only"
        if not chain.rpc_url:
            return False, "arbitrum rpc not configured"
        if not self.settings.execution_wallet_address:
            return False, "execution wallet address not configured"
        if not self.settings.execution_private_key:
            return False, "execution private key not configured"
        if not chain.is_supported_token(chain.stable_symbol):
            return False, f"stable token {chain.stable_symbol} is not configured for execution"
        return True, "ready"

    def execute_candidate(self, chain: ChainDefinition, candidate: RouteCandidate) -> ExecutionResult:
        allowed, reason = self.can_execute(chain)
        if not allowed:
            return ExecutionResult(
                success=False,
                chain=chain.slug,
                route=candidate.route_string(),
                start_token=candidate.route[0].from_token if candidate.route else chain.stable_symbol,
                end_token=candidate.route[-1].to_token if candidate.route else chain.stable_symbol,
                start_balance_units=0,
                end_balance_units=0,
                gross_profit_usd=0.0,
                gas_cost_usd=0.0,
                realized_net_profit_usd=0.0,
                trade_legs=[],
                message=reason,
                raw_json={"reason": reason},
            )

        if not candidate.route:
            return ExecutionResult(
                success=False,
                chain=chain.slug,
                route="",
                start_token=chain.stable_symbol,
                end_token=chain.stable_symbol,
                start_balance_units=0,
                end_balance_units=0,
                gross_profit_usd=0.0,
                gas_cost_usd=0.0,
                realized_net_profit_usd=0.0,
                trade_legs=[],
                message="candidate has no route steps",
                raw_json={"reason": "candidate has no route steps"},
            )

        if candidate.route[0].from_token != chain.stable_symbol or candidate.route[-1].to_token != chain.stable_symbol:
            return ExecutionResult(
                success=False,
                chain=chain.slug,
                route=candidate.route_string(),
                start_token=candidate.route[0].from_token,
                end_token=candidate.route[-1].to_token,
                start_balance_units=0,
                end_balance_units=0,
                gross_profit_usd=0.0,
                gas_cost_usd=0.0,
                realized_net_profit_usd=0.0,
                trade_legs=[],
                message="real executor currently supports stable-quoted round trips only",
                raw_json={"reason": "unsupported route shape"},
            )

        w3 = self._get_web3(chain)
        account = Account.from_key(self.settings.execution_private_key)
        wallet_address = Web3.to_checksum_address(self.settings.execution_wallet_address)
        if Web3.to_checksum_address(account.address) != wallet_address:
            return ExecutionResult(
                success=False,
                chain=chain.slug,
                route=candidate.route_string(),
                start_token=candidate.route[0].from_token,
                end_token=candidate.route[-1].to_token,
                start_balance_units=0,
                end_balance_units=0,
                gross_profit_usd=0.0,
                gas_cost_usd=0.0,
                realized_net_profit_usd=0.0,
                trade_legs=[],
                message="execution wallet address does not match private key",
                raw_json={"reason": "wallet mismatch"},
            )

        start_token = candidate.route[0].from_token
        start_token_address = chain.address_for(start_token)
        end_token = candidate.route[-1].to_token
        end_token_address = chain.address_for(end_token)
        if not start_token_address or not end_token_address:
            return ExecutionResult(
                success=False,
                chain=chain.slug,
                route=candidate.route_string(),
                start_token=start_token,
                end_token=end_token,
                start_balance_units=0,
                end_balance_units=0,
                gross_profit_usd=0.0,
                gas_cost_usd=0.0,
                realized_net_profit_usd=0.0,
                trade_legs=[],
                message="route uses unsupported token addresses",
                raw_json={"reason": "unsupported tokens"},
            )

        start_amount_units = self._usd_amount_to_token_units(chain, start_token, candidate.amount_in_usd)
        if start_amount_units <= 0:
            return ExecutionResult(
                success=False,
                chain=chain.slug,
                route=candidate.route_string(),
                start_token=start_token,
                end_token=end_token,
                start_balance_units=0,
                end_balance_units=0,
                gross_profit_usd=0.0,
                gas_cost_usd=0.0,
                realized_net_profit_usd=0.0,
                trade_legs=[],
                message="invalid start amount for execution",
                raw_json={"reason": "invalid start amount"},
            )

        token_contract = self._erc20_contract(w3, start_token_address)
        initial_start_balance = int(token_contract.functions.balanceOf(wallet_address).call())
        if initial_start_balance < start_amount_units:
            return ExecutionResult(
                success=False,
                chain=chain.slug,
                route=candidate.route_string(),
                start_token=start_token,
                end_token=end_token,
                start_balance_units=initial_start_balance,
                end_balance_units=0,
                gross_profit_usd=0.0,
                gas_cost_usd=0.0,
                realized_net_profit_usd=0.0,
                trade_legs=[],
                message=f"insufficient {start_token} balance for execution",
                raw_json={"reason": "insufficient balance", "required_units": start_amount_units, "available_units": initial_start_balance},
            )

        current_sell_amount = start_amount_units
        current_sell_token = start_token
        trade_legs: list[TradeLegResult] = []
        total_gas_native_wei = 0

        for step in candidate.route:
            if step.from_token != current_sell_token:
                return ExecutionResult(
                    success=False,
                    chain=chain.slug,
                    route=candidate.route_string(),
                    start_token=start_token,
                    end_token=end_token,
                    start_balance_units=initial_start_balance,
                    end_balance_units=0,
                    gross_profit_usd=0.0,
                    gas_cost_usd=0.0,
                    realized_net_profit_usd=0.0,
                    trade_legs=trade_legs,
                    message="route token sequence changed during execution",
                    raw_json={"reason": "route mismatch", "expected": current_sell_token, "found": step.from_token},
                )

            sell_token_address = chain.address_for(step.from_token)
            buy_token_address = chain.address_for(step.to_token)
            if not sell_token_address or not buy_token_address:
                return ExecutionResult(
                    success=False,
                    chain=chain.slug,
                    route=candidate.route_string(),
                    start_token=start_token,
                    end_token=end_token,
                    start_balance_units=initial_start_balance,
                    end_balance_units=0,
                    gross_profit_usd=0.0,
                    gas_cost_usd=0.0,
                    realized_net_profit_usd=0.0,
                    trade_legs=trade_legs,
                    message=f"missing token address for {step.from_token}->{step.to_token}",
                    raw_json={"reason": "missing token address"},
                )

            quote = self.zero_x_client.get_quote(chain.chain_id, sell_token_address, buy_token_address, current_sell_amount)
            approval_tx_hash, approval_gas_native_wei = self._ensure_allowance(
                w3=w3,
                account=account,
                wallet_address=wallet_address,
                token_address=sell_token_address,
                spender=quote.allowance_target,
                required_amount=current_sell_amount,
            )
            total_gas_native_wei += approval_gas_native_wei
            buy_balance_before = int(self._erc20_contract(w3, buy_token_address).functions.balanceOf(wallet_address).call())
            tx_hash, sent_tx = self._send_quote_transaction(w3, account, quote)

            receipt = w3.eth.wait_for_transaction_receipt(HexBytes(tx_hash), timeout=self.settings.execution_tx_timeout_seconds)
            if receipt.status != 1:
                return ExecutionResult(
                    success=False,
                    chain=chain.slug,
                    route=candidate.route_string(),
                    start_token=start_token,
                    end_token=end_token,
                    start_balance_units=initial_start_balance,
                    end_balance_units=0,
                    gross_profit_usd=0.0,
                    gas_cost_usd=0.0,
                    realized_net_profit_usd=0.0,
                    trade_legs=trade_legs,
                    message=f"swap transaction failed for {step.from_token}->{step.to_token}",
                    raw_json={"reason": "swap failed", "tx_hash": tx_hash},
                )

            effective_gas_price = int(getattr(receipt, "effectiveGasPrice", 0) or sent_tx.get("gasPrice") or sent_tx.get("maxFeePerGas") or 0)
            total_gas_native_wei += int(receipt.gasUsed) * effective_gas_price

            buy_balance_after = int(self._erc20_contract(w3, buy_token_address).functions.balanceOf(wallet_address).call())
            actual_received_units = max(0, buy_balance_after - buy_balance_before)
            if actual_received_units <= 0:
                return ExecutionResult(
                    success=False,
                    chain=chain.slug,
                    route=candidate.route_string(),
                    start_token=start_token,
                    end_token=end_token,
                    start_balance_units=initial_start_balance,
                    end_balance_units=buy_balance_after,
                    gross_profit_usd=0.0,
                    gas_cost_usd=self._gas_cost_usd(chain, w3, total_gas_native_wei),
                    realized_net_profit_usd=-self._gas_cost_usd(chain, w3, total_gas_native_wei),
                    trade_legs=trade_legs,
                    message=f"swap produced zero output for {step.from_token}->{step.to_token}",
                    raw_json={"reason": "zero output", "tx_hash": tx_hash},
                )
            trade_legs.append(
                TradeLegResult(
                    sell_token=step.from_token,
                    buy_token=step.to_token,
                    sell_amount_units=current_sell_amount,
                    buy_amount_units=actual_received_units,
                    tx_hash=tx_hash,
                    gas_used=int(receipt.gasUsed),
                    gas_cost_native_wei=int(receipt.gasUsed) * effective_gas_price,
                    approval_tx_hash=approval_tx_hash,
                    allowance_target=quote.allowance_target,
                    quote=quote.raw_json,
                )
            )
            current_sell_amount = actual_received_units
            current_sell_token = step.to_token

        final_start_balance = int(self._erc20_contract(w3, start_token_address).functions.balanceOf(wallet_address).call())
        final_end_balance = int(self._erc20_contract(w3, end_token_address).functions.balanceOf(wallet_address).call())
        gas_cost_usd = self._gas_cost_usd(chain, w3, total_gas_native_wei)
        gross_profit_usd = self._token_units_to_usd(chain, start_token, final_end_balance - initial_start_balance)
        realized_net_profit_usd = gross_profit_usd - gas_cost_usd

        return ExecutionResult(
            success=True,
            chain=chain.slug,
            route=candidate.route_string(),
            start_token=start_token,
            end_token=end_token,
            start_balance_units=initial_start_balance,
            end_balance_units=final_end_balance,
            gross_profit_usd=gross_profit_usd,
            gas_cost_usd=gas_cost_usd,
            realized_net_profit_usd=realized_net_profit_usd,
            trade_legs=trade_legs,
            message="execution completed",
            raw_json={
                "candidate": candidate.to_dict(),
                "trade_legs": [self._trade_leg_to_dict(leg) for leg in trade_legs],
                "gas_cost_usd": gas_cost_usd,
                "gross_profit_usd": gross_profit_usd,
                "realized_net_profit_usd": realized_net_profit_usd,
            },
        )

    def _get_web3(self, chain: ChainDefinition) -> Web3:
        cached = self._web3_cache.get(chain.slug)
        if cached is not None:
            return cached
        if not chain.rpc_url:
            raise ValueError(f"RPC URL missing for chain {chain.slug}")
        web3 = Web3(Web3.HTTPProvider(chain.rpc_url, request_kwargs={"timeout": self.settings.execution_tx_timeout_seconds}))
        if not web3.is_connected():
            raise ConnectionError(f"Unable to connect to RPC for {chain.slug}")
        self._web3_cache[chain.slug] = web3
        return web3

    def _erc20_contract(self, web3: Web3, address: str):
        return web3.eth.contract(address=Web3.to_checksum_address(address), abi=ERC20_ABI)

    def _ensure_allowance(
        self,
        *,
        w3: Web3,
        account,
        wallet_address: str,
        token_address: str,
        spender: str | None,
        required_amount: int,
    ) -> tuple[str | None, int]:
        if not spender:
            return None, 0
        contract = self._erc20_contract(w3, token_address)
        allowance = int(contract.functions.allowance(wallet_address, Web3.to_checksum_address(spender)).call())
        if allowance >= required_amount:
            return None, 0

        nonce = w3.eth.get_transaction_count(wallet_address)
        tx = contract.functions.approve(Web3.to_checksum_address(spender), MAX_UINT256).build_transaction(
            {
                "from": wallet_address,
                "nonce": nonce,
                "chainId": w3.eth.chain_id,
                "gasPrice": w3.eth.gas_price,
            }
        )
        tx.setdefault("gas", int(w3.eth.estimate_gas(tx) * 1.2))
        signed = account.sign_transaction(tx)
        raw_tx = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction", None)
        if raw_tx is None:
            raise RuntimeError("unable to build approval raw transaction")
        tx_hash = w3.eth.send_raw_transaction(raw_tx)
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=self.settings.execution_tx_timeout_seconds)
        if receipt.status != 1:
            raise RuntimeError(f"approval transaction failed for {token_address}")
        effective_gas_price = int(getattr(receipt, "effectiveGasPrice", 0) or tx.get("gasPrice") or tx.get("maxFeePerGas") or 0)
        return tx_hash.hex(), int(receipt.gasUsed) * effective_gas_price

    def _send_quote_transaction(self, w3: Web3, account, quote: SwapQuote) -> tuple[str, dict[str, Any]]:
        transaction = dict(quote.transaction or {})
        if not transaction:
            raise RuntimeError("0x quote did not return transaction data")
        wallet_address = Web3.to_checksum_address(self.settings.execution_wallet_address or account.address)
        tx: dict[str, Any] = {
            "from": wallet_address,
            "to": Web3.to_checksum_address(str(transaction["to"])),
            "data": HexBytes(transaction.get("data") or b""),
            "value": int(transaction.get("value") or 0),
            "nonce": w3.eth.get_transaction_count(wallet_address),
            "chainId": w3.eth.chain_id,
        }
        if transaction.get("gas"):
            tx["gas"] = int(transaction["gas"])
        else:
            tx["gas"] = int(w3.eth.estimate_gas(tx) * 1.2)
        if transaction.get("gasPrice"):
            tx["gasPrice"] = int(transaction["gasPrice"])
        elif transaction.get("maxFeePerGas") and transaction.get("maxPriorityFeePerGas"):
            tx["maxFeePerGas"] = int(transaction["maxFeePerGas"])
            tx["maxPriorityFeePerGas"] = int(transaction["maxPriorityFeePerGas"])
        else:
            tx["gasPrice"] = int(w3.eth.gas_price)

        signed = account.sign_transaction(tx)
        raw_tx = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction", None)
        if raw_tx is None:
            raise RuntimeError("unable to build swap raw transaction")
        tx_hash = w3.eth.send_raw_transaction(raw_tx)
        return tx_hash.hex(), tx

    def _gas_cost_usd(self, chain: ChainDefinition, w3: Web3, gas_native_wei: int) -> float:
        if gas_native_wei <= 0:
            return 0.0
        native_price_usd = self._native_price_usd(chain, w3)
        gas_native = Decimal(gas_native_wei) / Decimal(10**18)
        gas_usd = gas_native * Decimal(str(native_price_usd))
        return float(round(gas_usd, 6))

    def _native_price_usd(self, chain: ChainDefinition, w3: Web3) -> float:
        wrapped_symbol = "WETH" if chain.native_symbol == "ETH" else chain.native_symbol
        wrapped_address = chain.address_for(wrapped_symbol)
        stable_address = chain.address_for(chain.stable_symbol)
        if not wrapped_address or not stable_address:
            return 0.0
        quote_amount = 10 ** 18
        quote = self.zero_x_client.get_quote(chain.chain_id, wrapped_address, stable_address, quote_amount)
        if quote.buy_amount <= 0:
            return 0.0
        stable_decimals = chain.decimals_for(chain.stable_symbol) or 6
        native_price = Decimal(quote.buy_amount) / Decimal(10**stable_decimals)
        return float(native_price)

    def _usd_amount_to_token_units(self, chain: ChainDefinition, symbol: str, amount_usd: float) -> int:
        decimals = chain.decimals_for(symbol)
        if decimals is None:
            return 0
        amount = Decimal(str(amount_usd))
        return int(amount * Decimal(10**decimals))

    def _token_units_to_usd(self, chain: ChainDefinition, symbol: str, amount_units: int) -> float:
        decimals = chain.decimals_for(symbol)
        if decimals is None:
            return 0.0
        amount = Decimal(amount_units) / Decimal(10**decimals)
        return float(round(amount, 6))

    def _trade_leg_to_dict(self, leg: TradeLegResult) -> dict[str, Any]:
        return {
            "sell_token": leg.sell_token,
            "buy_token": leg.buy_token,
            "sell_amount_units": leg.sell_amount_units,
            "buy_amount_units": leg.buy_amount_units,
            "tx_hash": leg.tx_hash,
            "gas_used": leg.gas_used,
            "gas_cost_native_wei": leg.gas_cost_native_wei,
            "approval_tx_hash": leg.approval_tx_hash,
            "allowance_target": leg.allowance_target,
            "quote": leg.quote,
        }
