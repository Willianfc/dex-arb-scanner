from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from models import Opportunity, utc_now_iso

DB_PATH = Path(__file__).resolve().parent / "opportunities.db"

OPPORTUNITY_SCHEMA_COLUMNS: tuple[tuple[str, str], ...] = (
    ("created_at", "TEXT NOT NULL DEFAULT ''"),
    ("chain_id", "INTEGER NOT NULL DEFAULT 0"),
    ("chain", "TEXT NOT NULL DEFAULT ''"),
    ("strategy_type", "TEXT NOT NULL DEFAULT ''"),
    ("route", "TEXT NOT NULL DEFAULT ''"),
    ("data_source_buy", "TEXT NOT NULL DEFAULT ''"),
    ("data_source_sell", "TEXT NOT NULL DEFAULT ''"),
    ("buy_dex", "TEXT NOT NULL DEFAULT ''"),
    ("sell_dex", "TEXT NOT NULL DEFAULT ''"),
    ("buy_pool_address", "TEXT NOT NULL DEFAULT ''"),
    ("sell_pool_address", "TEXT NOT NULL DEFAULT ''"),
    ("buy_price_usd", "REAL NOT NULL DEFAULT 0"),
    ("sell_price_usd", "REAL NOT NULL DEFAULT 0"),
    ("real_data_confirmed", "INTEGER NOT NULL DEFAULT 0"),
    ("amount_in_usd", "REAL NOT NULL DEFAULT 0"),
    ("amount_out_usd", "REAL NOT NULL DEFAULT 0"),
    ("gross_profit_usd", "REAL NOT NULL DEFAULT 0"),
    ("gross_profit_pct", "REAL NOT NULL DEFAULT 0"),
    ("estimated_gas_usd", "REAL NOT NULL DEFAULT 0"),
    ("estimated_slippage_usd", "REAL NOT NULL DEFAULT 0"),
    ("net_profit_usd", "REAL NOT NULL DEFAULT 0"),
    ("net_profit_pct", "REAL NOT NULL DEFAULT 0"),
    ("status", "TEXT NOT NULL DEFAULT ''"),
    ("reason", "TEXT NOT NULL DEFAULT ''"),
    ("raw_json", "TEXT NOT NULL DEFAULT '{}'"),
)

OPPORTUNITY_INSERT_COLUMNS: tuple[str, ...] = tuple(column for column, _ in OPPORTUNITY_SCHEMA_COLUMNS)
_OPPORTUNITY_NUMERIC_COLUMNS = {
    "chain_id",
    "buy_price_usd",
    "sell_price_usd",
    "amount_in_usd",
    "amount_out_usd",
    "gross_profit_usd",
    "gross_profit_pct",
    "estimated_gas_usd",
    "estimated_slippage_usd",
    "net_profit_usd",
    "net_profit_pct",
}
_OPPORTUNITY_BOOL_COLUMNS = {"real_data_confirmed"}
_OPPORTUNITY_JSON_COLUMNS = {"raw_json"}
_OPPORTUNITY_ROUTE_COLUMNS = {"route"}


def _create_opportunities_table_sql() -> str:
    column_sql = ",\n                ".join(f"{name} {definition}" for name, definition in OPPORTUNITY_SCHEMA_COLUMNS)
    return f"""
            CREATE TABLE IF NOT EXISTS opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                {column_sql}
            )
            """


def _existing_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {str(row["name"]) for row in rows}


def _normalize_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def _normalize_number(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _normalize_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _normalize_bool_int(value: Any) -> int:
    return 1 if bool(value) else 0


def _normalize_json_text(value: Any, default: Any = None) -> str:
    if value is None:
        value = default if default is not None else {}
    return json.dumps(value, ensure_ascii=False, default=str)


def _normalize_route_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def _normalize_opportunity_value(column: str, payload: dict[str, Any]) -> Any:
    value = payload.get(column)
    if column == "created_at":
        return _normalize_text(value or utc_now_iso())
    if column in _OPPORTUNITY_NUMERIC_COLUMNS:
        return _normalize_int(value) if column == "chain_id" else _normalize_number(value)
    if column in _OPPORTUNITY_BOOL_COLUMNS:
        return _normalize_bool_int(value)
    if column in _OPPORTUNITY_JSON_COLUMNS:
        return _normalize_json_text(value)
    if column in _OPPORTUNITY_ROUTE_COLUMNS:
        return _normalize_route_text(value)
    return _normalize_text(value)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    item = dict(row)
    try:
        item["raw_json"] = json.loads(item.get("raw_json") or "{}")
    except json.JSONDecodeError:
        item["raw_json"] = {}
    return item


def _rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [_row_to_dict(row) or {} for row in rows]


def _approved_stats_from_connection(conn: sqlite3.Connection) -> dict[str, Any]:
    approved_count = conn.execute("SELECT COUNT(*) AS total FROM opportunities WHERE status='APPROVED'").fetchone()["total"]
    approved_total_net_profit_usd = conn.execute(
        "SELECT COALESCE(SUM(net_profit_usd), 0) AS value FROM opportunities WHERE status='APPROVED'"
    ).fetchone()["value"]
    approved_best_net_profit_usd = conn.execute(
        "SELECT COALESCE(MAX(net_profit_usd), 0) AS value FROM opportunities WHERE status='APPROVED'"
    ).fetchone()["value"]
    approved_best_net_profit_pct = conn.execute(
        "SELECT COALESCE(MAX(net_profit_pct), 0) AS value FROM opportunities WHERE status='APPROVED'"
    ).fetchone()["value"]
    latest_approved = conn.execute(
        "SELECT * FROM opportunities WHERE status='APPROVED' ORDER BY id DESC LIMIT 1"
    ).fetchone()

    return {
        "approved_count": approved_count,
        "approved_total_net_profit_usd": approved_total_net_profit_usd,
        "approved_best_net_profit_usd": approved_best_net_profit_usd,
        "approved_best_net_profit_pct": approved_best_net_profit_pct,
        "latest_approved": _row_to_dict(latest_approved),
    }


def ensure_schema() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.execute(_create_opportunities_table_sql())
        existing_columns = _existing_columns(conn, "opportunities")
        for column_name, column_definition in OPPORTUNITY_SCHEMA_COLUMNS:
            if column_name not in existing_columns:
                conn.execute(f"ALTER TABLE opportunities ADD COLUMN {column_name} {column_definition}")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scan_errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                source TEXT NOT NULL,
                chain TEXT NOT NULL,
                message TEXT NOT NULL,
                raw_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scan_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                source TEXT NOT NULL,
                chain TEXT NOT NULL,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL,
                raw_json TEXT NOT NULL
            )
            """
        )
        conn.commit()


def init_db() -> None:
    ensure_schema()


def save_scan_event(source: str, chain: str, event_type: str, message: str, raw_json: dict[str, Any] | None = None) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO scan_events (created_at, source, chain, event_type, message, raw_json)
            VALUES (datetime('now'), ?, ?, ?, ?, ?)
            """,
            (source, chain, event_type, message, json.dumps(raw_json or {}, ensure_ascii=False)),
        )
        conn.commit()


def save_opportunity(opportunity: Opportunity | dict[str, Any]) -> None:
    ensure_schema()
    payload = opportunity.to_dict() if isinstance(opportunity, Opportunity) else dict(opportunity)
    columns_sql = ", ".join(OPPORTUNITY_INSERT_COLUMNS)
    placeholders_sql = ", ".join("?" for _ in OPPORTUNITY_INSERT_COLUMNS)
    values = tuple(_normalize_opportunity_value(column, payload) for column in OPPORTUNITY_INSERT_COLUMNS)

    try:
        with get_connection() as conn:
            conn.execute(
                f"""
                INSERT INTO opportunities ({columns_sql})
                VALUES ({placeholders_sql})
                """,
                values,
            )
            conn.commit()
        print("[STORAGE] opportunity saved", flush=True)
    except Exception as exc:
        print(f"[STORAGE ERROR] failed to save opportunity: {exc}", flush=True)
        raise


def save_scan_error(source: str, chain: str, message: str, raw_json: dict[str, Any] | None = None) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO scan_errors (created_at, source, chain, message, raw_json)
            VALUES (datetime('now'), ?, ?, ?, ?)
            """,
            (source, chain, message, json.dumps(raw_json or {}, ensure_ascii=False)),
        )
        conn.commit()


def get_recent_opportunities(limit: int = 50) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM opportunities ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return _rows_to_dicts(rows)


def get_approved_opportunities(limit: int = 50) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM opportunities WHERE status='APPROVED' ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return _rows_to_dicts(rows)


def get_recent_errors(limit: int = 50) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM scan_errors ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        try:
            item["raw_json"] = json.loads(item["raw_json"])
        except json.JSONDecodeError:
            item["raw_json"] = {}
        result.append(item)
    return result


def get_dashboard_stats() -> dict[str, Any]:
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) AS total FROM opportunities").fetchone()["total"]
        approved = conn.execute("SELECT COUNT(*) AS total FROM opportunities WHERE status='APPROVED'").fetchone()["total"]
        rejected = conn.execute("SELECT COUNT(*) AS total FROM opportunities WHERE status='REJECTED'").fetchone()["total"]
        max_profit_usd = conn.execute("SELECT COALESCE(MAX(net_profit_usd), 0) AS value FROM opportunities").fetchone()["value"]
        max_profit = conn.execute("SELECT COALESCE(MAX(net_profit_pct), 0) AS value FROM opportunities").fetchone()["value"]
        avg_profit_usd = conn.execute("SELECT COALESCE(AVG(net_profit_usd), 0) AS value FROM opportunities").fetchone()["value"]
        avg_profit = conn.execute("SELECT COALESCE(AVG(net_profit_pct), 0) AS value FROM opportunities").fetchone()["value"]
        last_opportunity = conn.execute("SELECT * FROM opportunities ORDER BY id DESC LIMIT 1").fetchone()
        last_24h = conn.execute("SELECT COUNT(*) AS total FROM opportunities WHERE datetime(created_at) >= datetime('now', '-24 hours')").fetchone()["total"]
        recent_errors = conn.execute("SELECT COUNT(*) AS total FROM scan_errors WHERE datetime(created_at) >= datetime('now', '-24 hours')").fetchone()["total"]
        real_confirmed = conn.execute("SELECT COUNT(*) AS total FROM opportunities WHERE real_data_confirmed=1").fetchone()["total"]
        last_query = conn.execute("SELECT * FROM scan_events ORDER BY id DESC LIMIT 1").fetchone()
        approved_stats = _approved_stats_from_connection(conn)

    return {
        "total_opportunities": total,
        "total_approved": approved,
        "total_rejected": rejected,
        "max_net_profit_usd": max_profit_usd,
        "max_net_profit_pct": max_profit,
        "avg_net_profit_usd": avg_profit_usd,
        "avg_net_profit_pct": avg_profit,
        "last_opportunity": _row_to_dict(last_opportunity),
        "last_24h_count": last_24h,
        "recent_errors_count": recent_errors,
        "last_real_query": _row_to_dict(last_query),
        "total_real_data_confirmed": real_confirmed,
        **approved_stats,
    }


def get_approved_stats() -> dict[str, Any]:
    with get_connection() as conn:
        return _approved_stats_from_connection(conn)


def get_recent_scan_events(limit: int = 50) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM scan_events ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        try:
            item["raw_json"] = json.loads(item["raw_json"])
        except json.JSONDecodeError:
            item["raw_json"] = {}
        result.append(item)
    return result
