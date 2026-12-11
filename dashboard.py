from __future__ import annotations

from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from config import load_settings
from storage import (
    get_approved_opportunities,
    get_approved_stats,
    get_dashboard_stats,
    get_recent_errors,
    get_recent_opportunities,
    init_db,
)

app = FastAPI(title="DeFi Combo Scanner Dashboard")


def _escape(value: Any) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _status_badge(status: str) -> str:
    normalized = (status or "").upper()
    if normalized == "APPROVED":
        return "badge badge-approved"
    if normalized == "REJECTED":
        return "badge badge-rejected"
    return "badge badge-neutral"


def _render_dashboard_html(refresh_seconds: int) -> str:
    html = """
<!doctype html>
<html lang="pt-BR">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>DeFi Combo Scanner</title>
    <style>
      :root {
        --bg: #071114;
        --panel: #0d1b20;
        --panel-2: #10252b;
        --border: rgba(255,255,255,0.08);
        --text: #e7f6f7;
        --muted: #8ea8ad;
        --green: #19d18b;
        --green-soft: rgba(25, 209, 139, 0.14);
        --red: #ff6b7a;
        --red-soft: rgba(255, 107, 122, 0.14);
        --yellow: #f9c74f;
        --blue: #38bdf8;
        --shadow: 0 16px 40px rgba(0,0,0,0.28);
      }

      * { box-sizing: border-box; }
      html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; }
      body { min-height: 100vh; }

      .container { max-width: 1600px; margin: 0 auto; padding: 24px; }
      .header {
        display: flex; gap: 16px; justify-content: space-between; align-items: flex-start; flex-wrap: wrap;
        margin-bottom: 20px; padding: 22px; border: 1px solid var(--border); border-radius: 22px;
        background: linear-gradient(180deg, rgba(16,37,43,0.96), rgba(13,27,32,0.96)); box-shadow: var(--shadow);
      }
      .title-wrap h1 { margin: 0; font-size: 30px; letter-spacing: 0.2px; }
      .title-wrap p { margin: 6px 0 0; color: var(--muted); }
      .status-row { display: flex; gap: 10px; flex-wrap: wrap; justify-content: flex-end; }
      .sys-pill {
        border: 1px solid var(--border); background: rgba(255,255,255,0.03); color: var(--text);
        padding: 9px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; letter-spacing: .3px;
      }
      .sys-pill.green { color: var(--green); background: var(--green-soft); border-color: rgba(25,209,139,.25); }
      .sys-pill.blue { color: var(--blue); background: rgba(56,189,248,.12); border-color: rgba(56,189,248,.24); }
      .sys-pill.yellow { color: var(--yellow); background: rgba(249,199,79,.12); border-color: rgba(249,199,79,.22); }

      .toolbar { display: flex; justify-content: space-between; align-items: center; margin: 18px 0 12px; gap: 12px; flex-wrap: wrap; }
      .toolbar .left, .toolbar .right { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
      .button {
        border: 1px solid var(--border); background: linear-gradient(180deg, rgba(255,255,255,0.06), rgba(255,255,255,0.03));
        color: var(--text); padding: 11px 14px; border-radius: 14px; cursor: pointer; font-weight: 600;
      }
      .button:hover { transform: translateY(-1px); border-color: rgba(255,255,255,0.16); }
      .timestamp { color: var(--muted); font-size: 13px; }

      .grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 18px; }
      .card {
        background: linear-gradient(180deg, var(--panel), var(--panel-2)); border: 1px solid var(--border);
        border-radius: 18px; padding: 18px; box-shadow: var(--shadow); min-height: 112px;
      }
      .card .label { color: var(--muted); font-size: 13px; letter-spacing: .2px; }
      .card .value { margin-top: 12px; font-size: 28px; font-weight: 800; line-height: 1; }
      .card .sub { margin-top: 8px; color: var(--muted); font-size: 12px; }
      .card.green .value { color: var(--green); }
      .card.red .value { color: var(--red); }
      .card.blue .value { color: var(--blue); }
      .card.yellow .value { color: var(--yellow); }

      .approved-overview { margin-bottom: 18px; }
      .approved-summary-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; margin-bottom: 14px; }
      .approved-summary-grid .card { min-height: 106px; }
      .approved-hero {
        background: linear-gradient(180deg, rgba(13, 29, 19, 0.98), rgba(10, 22, 15, 0.98));
        border: 1px solid rgba(25, 209, 139, 0.22);
        border-radius: 22px;
        box-shadow: var(--shadow);
        padding: 18px;
      }
      .approved-hero-header {
        display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; flex-wrap: wrap;
        margin-bottom: 14px;
      }
      .approved-hero-header h2 { margin: 0; font-size: 20px; color: var(--green); }
      .approved-hero-header p { margin: 6px 0 0; color: var(--muted); }
      .approved-hero-badge {
        display: inline-flex; align-items: center; gap: 8px; border-radius: 999px; padding: 8px 12px;
        background: var(--green-soft); color: var(--green); border: 1px solid rgba(25,209,139,.28); font-weight: 800;
      }
      .approved-hero-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
      .approved-hero-item {
        border: 1px solid rgba(255,255,255,0.08);
        background: rgba(255,255,255,0.03);
        border-radius: 16px;
        padding: 12px 14px;
        min-height: 86px;
      }
      .approved-hero-item .label { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .07em; }
      .approved-hero-item .value { margin-top: 8px; font-size: 14px; font-weight: 700; line-height: 1.45; }
      .approved-hero-item .subvalue { margin-top: 4px; font-size: 12px; color: var(--muted); }
      .approved-hero-empty {
        border: 1px dashed rgba(25, 209, 139, 0.22);
        border-radius: 18px;
        background: rgba(25, 209, 139, 0.06);
        padding: 26px 18px;
        text-align: center;
        color: var(--muted);
      }
      .approved-hero-empty strong { display: block; color: var(--text); margin-bottom: 8px; }

      .filter-group { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
      .filter-button {
        border: 1px solid var(--border);
        background: rgba(255,255,255,0.04);
        color: var(--text);
        padding: 8px 12px;
        border-radius: 999px;
        cursor: pointer;
        font-size: 12px;
        font-weight: 800;
      }
      .filter-button.active {
        background: var(--green-soft);
        color: var(--green);
        border-color: rgba(25,209,139,.24);
      }
      .stack-cell { display: flex; flex-direction: column; gap: 3px; }
      .stack-main { font-weight: 700; }
      .stack-sub { color: var(--muted); font-size: 12px; }

      .section {
        background: linear-gradient(180deg, var(--panel), var(--panel-2)); border: 1px solid var(--border);
        border-radius: 20px; box-shadow: var(--shadow); overflow: hidden; margin-top: 16px;
      }
      .section-header {
        display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;
        padding: 18px 18px 14px; border-bottom: 1px solid var(--border);
      }
      .section-header h2 { margin: 0; font-size: 18px; }
      .section-header p { margin: 4px 0 0; color: var(--muted); }

      .table-wrap { overflow-x: auto; }
      table { width: 100%; border-collapse: collapse; min-width: 1400px; }
      thead th {
        text-align: left; font-size: 12px; text-transform: uppercase; letter-spacing: .08em;
        color: var(--muted); background: rgba(255,255,255,0.02); padding: 14px 14px; position: sticky; top: 0; z-index: 1;
        border-bottom: 1px solid var(--border);
      }
      tbody td { padding: 14px 14px; border-bottom: 1px solid rgba(255,255,255,0.05); font-size: 13px; vertical-align: top; }
      tbody tr:hover { background: rgba(255,255,255,0.03); }
      .approved-text { color: var(--green); font-weight: 800; }
      .rejected-text { color: var(--red); font-weight: 800; }
      .positive { color: var(--green); font-weight: 700; }
      .negative { color: var(--red); font-weight: 700; }
      .badge { display: inline-flex; align-items: center; gap: 6px; padding: 6px 10px; border-radius: 999px; font-size: 12px; font-weight: 800; }
      .badge-approved { background: var(--green-soft); color: var(--green); }
      .badge-rejected { background: var(--red-soft); color: var(--red); }
      .badge-neutral { background: rgba(255,255,255,0.06); color: var(--muted); }

      .empty-state {
        padding: 28px 18px; color: var(--muted); text-align: center; border-top: 1px dashed rgba(255,255,255,0.08);
      }
      .empty-state strong { color: var(--text); display: block; margin-bottom: 6px; }

      .errors-list { display: grid; gap: 12px; padding: 16px; }
      .error-item {
        border: 1px solid var(--border); background: rgba(255,255,255,0.02); border-radius: 16px; padding: 14px 16px;
        display: flex; justify-content: space-between; gap: 12px; align-items: flex-start;
      }
      .error-item h4 { margin: 0 0 6px; font-size: 14px; }
      .error-item p { margin: 0; color: var(--muted); font-size: 13px; }
      .error-meta { color: var(--muted); font-size: 12px; white-space: nowrap; }

      .loading { padding: 18px; color: var(--muted); }
      .footer-note { margin-top: 12px; color: var(--muted); font-size: 12px; }

      @media (max-width: 1200px) { .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } table { min-width: 1200px; } }
      @media (max-width: 760px) {
        .container { padding: 16px; }
        .header { padding: 18px; }
        .title-wrap h1 { font-size: 24px; }
        .grid { grid-template-columns: 1fr; }
        .approved-summary-grid, .approved-hero-grid { grid-template-columns: 1fr; }
        .section-header, .toolbar { flex-direction: column; align-items: flex-start; }
        table { min-width: 1080px; }
      }
    </style>
  </head>
  <body>
    <div class="container">
      <header class="header">
        <div class="title-wrap">
          <h1>DeFi Combo Scanner</h1>
          <p>Dados reais de DEX/API · Execução real habilitada · Sem dados inventados</p>
        </div>
        <div class="status-row">
          <span class="sys-pill green">REAL DATA ONLY</span>
          <span class="sys-pill blue">REAL EXECUTION</span>
          <span class="sys-pill yellow">READ ONLY</span>
        </div>
      </header>

      <div class="toolbar">
        <div class="left">
          <button class="button" id="refresh-button">Atualizar agora</button>
          <span class="timestamp" id="updated-at">Carregando...</span>
        </div>
        <div class="right">
          <span class="timestamp" id="seconds-since">Atualizado há 0s</span>
        </div>
      </div>

      <section class="approved-overview">
        <div class="approved-summary-grid" id="approved-summary-grid">
          <div class="card green"><div class="label">Total APPROVED</div><div class="value">0</div><div class="sub">oportunidades aprovadas</div></div>
          <div class="card blue"><div class="label">Lucro líquido total APPROVED</div><div class="value">$0.0000</div><div class="sub">soma das oportunidades aprovadas</div></div>
          <div class="card green"><div class="label">Melhor APPROVED em USD</div><div class="value">$0.0000</div><div class="sub">maior lucro líquido observado</div></div>
          <div class="card green"><div class="label">Melhor APPROVED em %</div><div class="value">0.00%</div><div class="sub">maior retorno percentual observado</div></div>
          <div class="card yellow"><div class="label">Última APPROVED</div><div class="value">—</div><div class="sub">aguardando oportunidade aprovada</div></div>
        </div>

        <div class="approved-hero" id="latest-approved-card">
          <div class="approved-hero-empty">
            <strong>Nenhuma oportunidade aprovada ainda.</strong>
            O scanner encontrou rotas, mas nenhuma passou nos filtros de lucro líquido.
          </div>
        </div>
      </section>

      <section class="grid" id="stats-grid">
        <div class="card"><div class="label">Total analisadas</div><div class="value">0</div><div class="sub">oportunidades avaliadas</div></div>
        <div class="card green"><div class="label">Approved</div><div class="value">0</div><div class="sub">passaram nos filtros</div></div>
        <div class="card red"><div class="label">Rejected</div><div class="value">0</div><div class="sub">bloqueadas por risco/dados</div></div>
        <div class="card blue"><div class="label">Melhor lucro líquido %</div><div class="value">0.00%</div><div class="sub">maior retorno observado</div></div>
        <div class="card"><div class="label">Lucro médio %</div><div class="value">0.00%</div><div class="sub">média das oportunidades</div></div>
        <div class="card yellow"><div class="label">Última consulta real</div><div class="value">—</div><div class="sub">source/API mais recente</div></div>
        <div class="card"><div class="label">Oportunidades 24h</div><div class="value">0</div><div class="sub">últimas 24 horas</div></div>
        <div class="card red"><div class="label">Erros recentes</div><div class="value">0</div><div class="sub">últimas 24 horas</div></div>
      </section>

      <section class="section">
        <div class="section-header">
          <div>
            <h2>Oportunidades recentes</h2>
            <p>Comparações reais de preço entre DEXs e rotas suportadas por pools reais.</p>
          </div>
          <div class="filter-group" id="opportunity-filters">
            <button class="filter-button active" type="button" data-filter="all">Todas</button>
            <button class="filter-button" type="button" data-filter="approved">Approved</button>
            <button class="filter-button" type="button" data-filter="rejected">Rejected</button>
          </div>
        </div>
        <div class="table-wrap" id="opportunities-wrap">
          <div class="loading">Carregando oportunidades...</div>
        </div>
      </section>

      <section class="section">
        <div class="section-header">
          <div>
            <h2>Oportunidades aprovadas</h2>
            <p>Somente registros com <strong>status='APPROVED'</strong>.</p>
          </div>
          <span class="badge badge-approved">APPROVED only</span>
        </div>
        <div class="table-wrap" id="approved-opportunities-wrap">
          <div class="loading">Carregando oportunidades aprovadas...</div>
        </div>
      </section>

      <section class="section">
        <div class="section-header">
          <div>
            <h2>Erros recentes</h2>
            <p>Falhas de API/RPC/consulta registradas pelo scanner.</p>
          </div>
          <span class="badge badge-neutral">Leitura somente</span>
        </div>
        <div id="errors-wrap" class="errors-list">
          <div class="loading">Carregando erros...</div>
        </div>
      </section>

      <div class="footer-note">Dados reais: SIM · Execução real: SIM · Dashboard somente leitura</div>
    </div>

    <script>
      const REFRESH_SECONDS = __REFRESH_SECONDS__;
      let lastRefresh = Date.now();
      let opportunityFilter = 'all';
      let allOpportunities = [];
      let approvedOpportunities = [];

      function shortAddress(value) {
        const text = String(value || '');
        if (!text) return '—';
        if (text.length <= 12) return `<span title="${escapeHtml(text)}">${escapeHtml(text)}</span>`;
        const short = `${text.slice(0, 6)}...${text.slice(-4)}`;
        return `<span title="${escapeHtml(text)}">${escapeHtml(short)}</span>`;
      }

      function formatSignedMoney(value, decimals = 4) {
        const n = Number(value ?? 0);
        const absolute = fmtNumber(Math.abs(n), decimals);
        const sign = n > 0 ? '+' : n < 0 ? '-' : '';
        return `${sign}$${absolute}`;
      }

      function formatSignedPercent(value, decimals = 2) {
        const n = Number(value ?? 0);
        const absolute = fmtNumber(Math.abs(n), decimals);
        const sign = n > 0 ? '+' : n < 0 ? '-' : '';
        return `${sign}${absolute}%`;
      }

      function renderDexPool(dex, pool) {
        const dexText = escapeHtml(dex || '—');
        const poolText = shortAddress(pool);
        return `
          <div class="stack-cell">
            <div class="stack-main">${dexText}</div>
            <div class="stack-sub">${poolText}</div>
          </div>
        `;
      }

      function escapeHtml(value) {
        return String(value ?? '')
          .replaceAll('&', '&amp;')
          .replaceAll('<', '&lt;')
          .replaceAll('>', '&gt;')
          .replaceAll('"', '&quot;');
      }

      function fmtNumber(value, decimals = 2) {
        const n = Number(value ?? 0);
        return Number.isFinite(n) ? n.toFixed(decimals) : (0).toFixed(decimals);
      }

      function badgeForStatus(status) {
        const normalized = String(status || '').toUpperCase();
        if (normalized === 'APPROVED') return '<span class="badge badge-approved">APPROVED</span>';
        if (normalized === 'REJECTED') return '<span class="badge badge-rejected">REJECTED</span>';
        return '<span class="badge badge-neutral">UNKNOWN</span>';
      }

      function updateOpportunityFilterButtons() {
        document.querySelectorAll('#opportunity-filters .filter-button').forEach(button => {
          button.classList.toggle('active', button.dataset.filter === opportunityFilter);
        });
      }

      function filteredOpportunities() {
        const normalized = String(opportunityFilter || 'all').toUpperCase();
        if (normalized === 'APPROVED') {
          return allOpportunities.filter(item => String(item.status || '').toUpperCase() === 'APPROVED');
        }
        if (normalized === 'REJECTED') {
          return allOpportunities.filter(item => String(item.status || '').toUpperCase() === 'REJECTED');
        }
        return allOpportunities;
      }

      function refreshTimer() {
        const elapsed = Math.max(0, Math.floor((Date.now() - lastRefresh) / 1000));
        document.getElementById('seconds-since').innerText = `Atualizado há ${elapsed}s`;
      }

      function renderStats(stats) {
        const lastQuery = stats.last_real_query ? `${stats.last_real_query.created_at} · ${stats.last_real_query.source}` : '—';
        const cards = [
          { label: 'Total analisadas', value: stats.total_opportunities ?? 0, sub: 'oportunidades avaliadas' },
          { label: 'Approved', value: stats.total_approved ?? 0, sub: 'passaram nos filtros', cls: 'green' },
          { label: 'Rejected', value: stats.total_rejected ?? 0, sub: 'bloqueadas por risco/dados', cls: 'red' },
          { label: 'Melhor lucro líquido USD', value: `$${fmtNumber(stats.max_net_profit_usd, 4)}`, sub: 'maior retorno observado', cls: 'blue' },
          { label: 'Melhor lucro líquido %', value: `${fmtNumber(stats.max_net_profit_pct, 2)}%`, sub: 'maior retorno observado' },
          { label: 'Lucro médio USD', value: `$${fmtNumber(stats.avg_net_profit_usd, 4)}`, sub: 'média das oportunidades' },
          { label: 'Lucro médio %', value: `${fmtNumber(stats.avg_net_profit_pct, 2)}%`, sub: 'média das oportunidades' },
          { label: 'Última consulta real', value: lastQuery, sub: 'source/API mais recente', cls: 'yellow' },
          { label: 'Oportunidades 24h', value: stats.last_24h_count ?? 0, sub: 'últimas 24 horas' },
          { label: 'Erros recentes', value: stats.recent_errors_count ?? 0, sub: 'últimas 24 horas', cls: 'red' },
        ];

        document.getElementById('stats-grid').innerHTML = cards.map(card => `
          <div class="card ${card.cls || ''}">
            <div class="label">${escapeHtml(card.label)}</div>
            <div class="value">${escapeHtml(card.value)}</div>
            <div class="sub">${escapeHtml(card.sub)}</div>
          </div>
        `).join('');

        document.getElementById('updated-at').innerText = `Atualizado em ${new Date().toLocaleTimeString()}`;
      }

      function renderApprovedSummary(stats) {
        const latest = stats.latest_approved || null;
        const cards = [
          { label: 'Total APPROVED', value: stats.approved_count ?? 0, sub: 'oportunidades aprovadas', cls: 'green' },
          { label: 'Lucro líquido total APPROVED', value: `$${fmtNumber(stats.approved_total_net_profit_usd, 4)}`, sub: 'soma dos lucros líquidos aprovados', cls: 'blue' },
          { label: 'Melhor APPROVED em USD', value: `$${fmtNumber(stats.approved_best_net_profit_usd, 4)}`, sub: 'maior lucro líquido observado', cls: 'green' },
          { label: 'Melhor APPROVED em %', value: `${fmtNumber(stats.approved_best_net_profit_pct, 2)}%`, sub: 'maior retorno percentual observado', cls: 'green' },
          { label: 'Última APPROVED', value: latest ? `${latest.created_at || '—'}` : '—', sub: latest ? `${latest.chain || '—'} · ${latest.route || '—'}` : 'aguardando oportunidade aprovada', cls: 'yellow' },
        ];

        document.getElementById('approved-summary-grid').innerHTML = cards.map(card => `
          <div class="card ${card.cls || ''}">
            <div class="label">${escapeHtml(card.label)}</div>
            <div class="value">${escapeHtml(card.value)}</div>
            <div class="sub">${escapeHtml(card.sub)}</div>
          </div>
        `).join('');
      }

      function renderLatestApprovedCard(opportunity) {
        const container = document.getElementById('latest-approved-card');
        if (!opportunity) {
          container.innerHTML = `
            <div class="approved-hero-empty">
              <strong>Nenhuma oportunidade aprovada ainda.</strong>
              O scanner encontrou rotas, mas nenhuma passou nos filtros de lucro líquido.
            </div>
          `;
          return;
        }

        const fullSource = `${opportunity.data_source_buy || ''}${opportunity.data_source_sell ? ' / ' + opportunity.data_source_sell : ''}`.trim() || '—';
        container.innerHTML = `
          <div class="approved-hero-header">
            <div>
              <h2>Última oportunidade APPROVED</h2>
              <p>Oportunidade aprovada mais recente salva no SQLite.</p>
            </div>
            <div class="approved-hero-badge">APPROVED</div>
          </div>
          <div class="approved-hero-grid">
            <div class="approved-hero-item">
              <div class="label">Horário</div>
              <div class="value">${escapeHtml(opportunity.created_at || '—')}</div>
            </div>
            <div class="approved-hero-item">
              <div class="label">Rede / Estratégia</div>
              <div class="value">${escapeHtml(opportunity.chain || '—')} · ${escapeHtml(opportunity.strategy_type || '—')}</div>
            </div>
            <div class="approved-hero-item">
              <div class="label">Rota / Par</div>
              <div class="value">${escapeHtml(opportunity.route || '—')}</div>
            </div>
            <div class="approved-hero-item">
              <div class="label">Comprar em</div>
              <div class="value">${renderDexPool(opportunity.buy_dex, opportunity.buy_pool_address)}</div>
            </div>
            <div class="approved-hero-item">
              <div class="label">Vender em</div>
              <div class="value">${renderDexPool(opportunity.sell_dex, opportunity.sell_pool_address)}</div>
            </div>
            <div class="approved-hero-item">
              <div class="label">Entrada / Saída estimada</div>
              <div class="value">${escapeHtml(`$${fmtNumber(opportunity.amount_in_usd, 2)} → $${fmtNumber(opportunity.amount_out_usd, 2)}`)}</div>
            </div>
            <div class="approved-hero-item">
              <div class="label">Lucro líquido</div>
              <div class="value ${Number(opportunity.net_profit_usd) >= 0 ? 'positive' : 'negative'}">${escapeHtml(`${formatSignedMoney(opportunity.net_profit_usd, 4)} (${formatSignedPercent(opportunity.net_profit_pct, 2)})`)}</div>
            </div>
            <div class="approved-hero-item">
              <div class="label">Gas / Slippage</div>
              <div class="value">${escapeHtml(`$${fmtNumber(opportunity.estimated_gas_usd, 2)} / $${fmtNumber(opportunity.estimated_slippage_usd, 2)}`)}</div>
            </div>
            <div class="approved-hero-item">
              <div class="label">Fonte dos dados</div>
              <div class="value">${escapeHtml(fullSource)}</div>
            </div>
            <div class="approved-hero-item">
              <div class="label">Execução real</div>
              <div class="value">SIM / on-chain</div>
              <div class="subvalue">Dashboard somente leitura</div>
            </div>
          </div>
        `;
      }

      function renderOpportunities(rows) {
        const container = document.getElementById('opportunities-wrap');
        if (!rows.length) {
          const emptyStates = {
            all: {
              title: 'Nenhuma oportunidade registrada ainda.',
              text: 'O scanner pode estar aguardando o próximo ciclo ou nenhuma rota passou nos filtros.',
            },
            approved: {
              title: 'Nenhuma oportunidade aprovada nesta visão.',
              text: 'A lista geral pode conter rejeitadas, mas nenhuma aprovada apareceu no filtro atual.',
            },
            rejected: {
              title: 'Nenhuma oportunidade rejeitada nesta visão.',
              text: 'O scanner ainda não registrou rejeições para o período filtrado.',
            },
          };
          const emptyState = emptyStates[String(opportunityFilter || 'all')] || emptyStates.all;
          container.innerHTML = `
            <div class="empty-state">
              <strong>${escapeHtml(emptyState.title)}</strong>
              ${escapeHtml(emptyState.text)}
            </div>
          `;
          return;
        }

        const columns = [
          ['Horário', 'created_at'],
          ['Rede', 'chain'],
          ['Estratégia', 'strategy_type'],
          ['Par/Rota', 'route'],
          ['Comprar em', 'buy_dex'],
          ['Vender em', 'sell_dex'],
          ['Pool compra', 'buy_pool_address'],
          ['Pool venda', 'sell_pool_address'],
          ['Entrada', 'amount_in_usd'],
          ['Saída estimada', 'amount_out_usd'],
          ['Lucro líquido USD', 'net_profit_usd'],
          ['Spread bruto %', 'gross_profit_pct'],
          ['Gas', 'estimated_gas_usd'],
          ['Slippage', 'estimated_slippage_usd'],
          ['Lucro líquido %', 'net_profit_pct'],
          ['Status', 'status'],
          ['Motivo', 'reason'],
          ['Fonte dos dados', 'data_source_buy'],
          ['Real data', 'real_data_confirmed'],
        ];

        const table = `
          <table>
            <thead>
              <tr>${columns.map(([label]) => `<th>${escapeHtml(label)}</th>`).join('')}</tr>
            </thead>
            <tbody>
              ${rows.map(row => `
                <tr>
                  <td>${escapeHtml(row.created_at || '')}</td>
                  <td>${escapeHtml(row.chain || '')}</td>
                  <td>${escapeHtml(row.strategy_type || '')}</td>
                  <td>${escapeHtml(row.route || '')}</td>
                  <td>${escapeHtml(row.buy_dex || '')}</td>
                  <td>${escapeHtml(row.sell_dex || '')}</td>
                  <td>${escapeHtml(row.buy_pool_address || '')}</td>
                  <td>${escapeHtml(row.sell_pool_address || '')}</td>
                  <td>${escapeHtml(`$${fmtNumber(row.amount_in_usd, 2)}`)}</td>
                  <td>${escapeHtml(`$${fmtNumber(row.amount_out_usd, 2)}`)}</td>
                  <td class="${Number(row.net_profit_usd) >= 0 ? 'positive' : 'negative'}">${escapeHtml(`$${fmtNumber(row.net_profit_usd, 4)}`)}</td>
                  <td class="${Number(row.gross_profit_pct) >= 0 ? 'positive' : 'negative'}">${fmtNumber(row.gross_profit_pct, 2)}%</td>
                  <td>${escapeHtml(`$${fmtNumber(row.estimated_gas_usd, 2)}`)}</td>
                  <td>${escapeHtml(`$${fmtNumber(row.estimated_slippage_usd, 2)}`)}</td>
                  <td class="${Number(row.net_profit_pct) >= 0 ? 'positive' : 'negative'}">${fmtNumber(row.net_profit_pct, 2)}%</td>
                  <td>${badgeForStatus(row.status)}</td>
                  <td>${escapeHtml(row.reason || '')}</td>
                  <td>${escapeHtml(`${row.data_source_buy || ''}${row.data_source_sell ? ' / ' + row.data_source_sell : ''}`)}</td>
                  <td>${row.real_data_confirmed ? 'SIM' : 'NÃO'}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        `;
        container.innerHTML = table;
      }

      function renderApprovedOpportunities(rows) {
        const container = document.getElementById('approved-opportunities-wrap');
        if (!rows.length) {
          container.innerHTML = `
            <div class="empty-state">
              <strong>Nenhuma oportunidade aprovada ainda.</strong>
              O scanner encontrou rotas, mas nenhuma passou nos filtros de lucro líquido.
            </div>
          `;
          return;
        }

        const table = `
          <table>
            <thead>
              <tr>
                <th>Horário</th>
                <th>Rede</th>
                <th>Estratégia</th>
                <th>Rota</th>
                <th>Comprar em</th>
                <th>Vender em</th>
                <th>Entrada</th>
                <th>Saída estimada</th>
                <th>Lucro líquido USD</th>
                <th>Lucro líquido %</th>
                <th>Gas</th>
                <th>Slippage</th>
                <th>Fonte</th>
              </tr>
            </thead>
            <tbody>
              ${rows.map(row => `
                <tr>
                  <td>${escapeHtml(row.created_at || '')}</td>
                  <td>${escapeHtml(row.chain || '')}</td>
                  <td>${escapeHtml(row.strategy_type || '')}</td>
                  <td>${escapeHtml(row.route || '')}</td>
                  <td>${renderDexPool(row.buy_dex, row.buy_pool_address)}</td>
                  <td>${renderDexPool(row.sell_dex, row.sell_pool_address)}</td>
                  <td>${escapeHtml(`$${fmtNumber(row.amount_in_usd, 2)}`)}</td>
                  <td>${escapeHtml(`$${fmtNumber(row.amount_out_usd, 2)}`)}</td>
                  <td class="${Number(row.net_profit_usd) >= 0 ? 'positive' : 'negative'}">${escapeHtml(formatSignedMoney(row.net_profit_usd, 4))}</td>
                  <td class="${Number(row.net_profit_pct) >= 0 ? 'positive' : 'negative'}">${escapeHtml(formatSignedPercent(row.net_profit_pct, 2))}</td>
                  <td>${escapeHtml(`$${fmtNumber(row.estimated_gas_usd, 2)}`)}</td>
                  <td>${escapeHtml(`$${fmtNumber(row.estimated_slippage_usd, 2)}`)}</td>
                  <td>${escapeHtml(`${row.data_source_buy || ''}${row.data_source_sell ? ' / ' + row.data_source_sell : ''}`)}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        `;
        container.innerHTML = table;
      }

      function renderFilteredOpportunities() {
        updateOpportunityFilterButtons();
        renderOpportunities(filteredOpportunities());
      }

      function renderErrors(rows) {
        const container = document.getElementById('errors-wrap');
        if (!rows.length) {
          container.innerHTML = `<div class="empty-state"><strong>Sem erros recentes.</strong></div>`;
          return;
        }

        container.innerHTML = rows.map(row => `
          <div class="error-item">
            <div>
              <h4>${escapeHtml(row.message || 'Erro')}</h4>
              <p>${escapeHtml(row.source || 'source/API')} · ${escapeHtml(row.chain || '')}</p>
            </div>
            <div class="error-meta">${escapeHtml(row.created_at || '')}</div>
          </div>
        `).join('');
      }

      async function loadData() {
        try {
          const [statsRes, approvedStatsRes, oppsRes, approvedRes, errorsRes] = await Promise.all([
            fetch('/api/stats'),
            fetch('/api/approved/stats'),
            fetch('/api/opportunities'),
            fetch('/api/approved'),
            fetch('/api/errors'),
          ]);

          const stats = await statsRes.json();
          const approvedStats = await approvedStatsRes.json();
          const opportunities = await oppsRes.json();
          const approved = await approvedRes.json();
          const errors = await errorsRes.json();

          renderStats(stats || {});
          renderApprovedSummary(approvedStats || {});
          renderLatestApprovedCard((approvedStats || {}).latest_approved || null);
          allOpportunities = Array.isArray(opportunities) ? opportunities : [];
          approvedOpportunities = Array.isArray(approved) ? approved : [];
          renderFilteredOpportunities();
          renderApprovedOpportunities(approvedOpportunities);
          renderErrors(Array.isArray(errors) ? errors : []);
          lastRefresh = Date.now();
          refreshTimer();
        } catch (error) {
          console.error(error);
        }
      }

      document.getElementById('refresh-button').addEventListener('click', loadData);
      document.querySelectorAll('#opportunity-filters .filter-button').forEach(button => {
        button.addEventListener('click', () => {
          opportunityFilter = button.dataset.filter || 'all';
          renderFilteredOpportunities();
        });
      });
      loadData();
      setInterval(refreshTimer, 1000);
      setInterval(loadData, REFRESH_SECONDS * 1000);
    </script>
  </body>
</html>
"""
    return html.replace("__REFRESH_SECONDS__", str(refresh_seconds))


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    settings = load_settings()
    return _render_dashboard_html(settings.dashboard_refresh_seconds)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/opportunities")
def api_opportunities() -> list[dict[str, Any]]:
    return get_recent_opportunities(100)


@app.get("/api/approved")
def api_approved_opportunities() -> list[dict[str, Any]]:
    return get_approved_opportunities(100)


@app.get("/api/stats")
def api_stats() -> dict[str, Any]:
    return get_dashboard_stats()


@app.get("/api/approved/stats")
def api_approved_stats() -> dict[str, Any]:
    return get_approved_stats()


@app.get("/api/errors")
def api_errors() -> list[dict[str, Any]]:
    return get_recent_errors(100)


def main() -> None:
    init_db()
    settings = load_settings()
    uvicorn.run(app, host=settings.dashboard_host, port=settings.dashboard_port, log_level="info")


if __name__ == "__main__":
    main()
