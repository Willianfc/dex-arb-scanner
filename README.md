# DEX Arbitrage Scanner

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-williandev-blue)](https://ko-fi.com/williandev)

Python bot that scans **live on-chain data** for DeFi arbitrage
opportunities (Furucombo-style) across **Arbitrum, Base, BSC and Polygon**,
estimates net profit after gas and fees, and can optionally execute real
swaps on Arbitrum via the **0x API** — fully opt-in and `DRY_RUN` by
default.

## Features

- **Live-data scanner** — queries real DEX pools/APIs per chain, no
  hardcoded/mock prices
- **Multi-chain** — Arbitrum, Base, BSC, Polygon toggles per env var
- **Net-profit estimation** — gross profit minus gas and fees before any
  execution attempt
- **Real execution (opt-in)** — Arbitrum wallet + ERC-20 approve + 0x swap
  signing, guarded by `REAL_EXECUTION_ENABLED` and `DRY_RUN`
- **SQLite persistence** — opportunities and errors stored locally
- **Local FastAPI dashboard** — live opportunities, errors and status
- **Telegram alerts** — optional notifications for profitable scans
- **Resilient loop** — per-iteration error handling keeps the bot alive

## Stack

Python 3.11+ · web3.py 7.x · FastAPI/uvicorn · httpx/requests · SQLite · 0x API.

## Quickstart

```powershell
cd defi_combo_scanner_bot_clean
python -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # fill in your keys
python main.py           # scanner loop
python dashboard.py      # local dashboard
```

## Configuration

Copy `.env.example` to `.env` (never commit `.env`):

| Variable | Where to get it |
|---|---|
| `RPC_ARBITRUM` / `RPC_BSC` / `RPC_BASE` / `RPC_POLYGON` | Free API key at alchemy.com (or any RPC provider) |
| `ZEROX_API_KEY` | 0x.org dashboard → API keys |
| `EXECUTION_WALLET_ADDRESS` / `EXECUTION_PRIVATE_KEY` | A **dedicated** hot wallet — never your main wallet |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | @BotFather / @userinfobot |
| `DRY_RUN` | `true` (default) — set `false` only for real execution |
| `REAL_EXECUTION_ENABLED` | `false` (default) — master switch for on-chain sends |
| `MIN_NET_PROFIT_USD`, `MAX_GAS_COST_USD`, `MAX_SLIPPAGE_PCT` | trade filters |

## ⚠️ Real-execution warning

Enabling `REAL_EXECUTION_ENABLED=true` + `DRY_RUN=false` makes the bot sign
and broadcast real swaps on Arbitrum with your private key. **You assume
all financial risk.** Use a dedicated low-balance wallet.

## Project structure

```
defi_combo_scanner_bot_clean/
├── main.py                 # scanner loop
├── config.py               # env-based settings
├── dashboard.py            # FastAPI dashboard
├── maintenance.py          # DB housekeeping
├── connectors/             # 0x client + DEX/API connectors
├── execution/              # real_trade_executor.py (Arbitrum swaps)
└── opportunities.db        # SQLite (gitignored)
```

## Known limitations

- Net-profit estimates ignore mempool competition — real fills can differ
- 0x API free tier has rate limits
- Real execution is Arbitrum-only (other chains scan-only)
- No flash-loan integration — capital comes from your wallet

## ⚠️ Responsible use

Arbitrage carries real financial risk (failed txs still cost gas).
Educational tool — always start with `DRY_RUN=true`.

---

## ☕ Support this project

This project is open-source and free. If it helped you, consider supporting —
it keeps development going and new bots coming.

[![Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/williandev)

**Crypto donations**

| Coin | Address |
|-------|----------|
| Solana (SOL) | `G72iZdL88jHPgU3N2nPACVea9vrXJnMPBEwFp7MKg1S3` |
| Ethereum (ETH) | `0x9B61b863a3B88feCb98F7530e6Caf7D620a35E6f` |
| Bitcoin (BTC) | `bc1qc7ds7jtypuc9tu09x8txvx5pfxaap8qtae7at7` |

**Contact:** willianfcamara.dev@gmail.com

---

---

# Scanner de Arbitragem em DEXs

Bot Python que varre **dados on-chain ao vivo** em busca de oportunidades de
arbitragem DeFi (estilo Furucombo) em **Arbitrum, Base, BSC e Polygon**,
estima lucro líquido após gas/fees e pode executar swaps reais na Arbitrum
via **API 0x** — totalmente opt-in e `DRY_RUN` por padrão.

## Features

- **Scanner com dados reais** — consulta pools/APIs reais por chain, sem
  mocks
- **Multi-chain** — toggles de Arbitrum, Base, BSC, Polygon via env
- **Estimativa de lucro líquido** — bruto menos gas/fees antes de executar
- **Execução real (opt-in)** — wallet Arbitrum + approve ERC-20 + assinatura
  de swap 0x, protegido por `REAL_EXECUTION_ENABLED` e `DRY_RUN`
- **SQLite** — oportunidades e erros persistidos localmente
- **Dashboard FastAPI local** — oportunidades, erros e status ao vivo
- **Alertas Telegram** — notificações opcionais de scans lucrativos
- **Loop resiliente** — tratamento de erro por iteração não derruba o bot

## Stack

Python 3.11+ · web3.py 7.x · FastAPI/uvicorn · httpx/requests · SQLite · API 0x.

## Como rodar

```powershell
cd defi_combo_scanner_bot_clean
python -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # preencha suas chaves
python main.py           # loop do scanner
python dashboard.py      # dashboard local
```

## Configuração

Copie `.env.example` para `.env` (nunca commite `.env`):

| Variável | Onde obter |
|---|---|
| `RPC_ARBITRUM` / `RPC_BSC` / `RPC_BASE` / `RPC_POLYGON` | Chave gratuita em alchemy.com (ou qualquer RPC) |
| `ZEROX_API_KEY` | dashboard da 0x.org → API keys |
| `EXECUTION_WALLET_ADDRESS` / `EXECUTION_PRIVATE_KEY` | Carteira hot **dedicada** — nunca a principal |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | @BotFather / @userinfobot |
| `DRY_RUN` | `true` (padrão) — só mude p/ `false` na execução real |
| `REAL_EXECUTION_ENABLED` | `false` (padrão) — chave-mestra de envio on-chain |
| `MIN_NET_PROFIT_USD`, `MAX_GAS_COST_USD`, `MAX_SLIPPAGE_PCT` | filtros |

## ⚠️ Aviso de execução real

Ativar `REAL_EXECUTION_ENABLED=true` + `DRY_RUN=false` faz o bot assinar e
enviar swaps reais na Arbitrum com sua chave privada. **Você assume todo o
risco financeiro.** Use carteira dedicada com saldo baixo.

## Limitações conhecidas

- A estimativa de lucro líquido ignora competição no mempool — fills reais
  podem divergir
- Free tier da API 0x tem rate limits
- Execução real só na Arbitrum (demais chains só scan)
- Sem flash loan — capital sai da sua carteira

## ⚠️ Uso responsável

Arbitragem tem risco financeiro real (txs falhas ainda custam gas).
Ferramenta educacional — comece sempre com `DRY_RUN=true`.

## ☕ Apoie o projeto

Este projeto é open-source e gratuito. Se ele te ajudou, considere apoiar —
ajuda a manter o desenvolvimento e novos bots chegando.

[![Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/williandev)

**Doações em cripto**

| Moeda | Endereço |
|-------|----------|
| Solana (SOL) | `G72iZdL88jHPgU3N2nPACVea9vrXJnMPBEwFp7MKg1S3` |
| Ethereum (ETH) | `0x9B61b863a3B88feCb98F7530e6Caf7D620a35E6f` |
| Bitcoin (BTC) | `bc1qc7ds7jtypuc9tu09x8txvx5pfxaap8qtae7at7` |

**Contato:** willianfcamara.dev@gmail.com
