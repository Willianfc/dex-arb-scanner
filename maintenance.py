from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "opportunities.db"
ERROR_TABLE_CANDIDATES = ("scan_errors", "scanner_errors", "api_errors", "error_logs", "errors")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def list_tables(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [str(row["name"]) for row in rows]


def table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    return table_name in list_tables(conn)


def detect_error_table(conn: sqlite3.Connection) -> str | None:
    tables = list_tables(conn)
    for candidate in ERROR_TABLE_CANDIDATES:
        if candidate in tables:
            return candidate
    for table_name in tables:
        if "error" in table_name.lower():
            return table_name
    return None


def table_row_count(conn: sqlite3.Connection, table_name: str) -> int:
    quoted = quote_identifier(table_name)
    row = conn.execute(f"SELECT COUNT(*) AS total FROM {quoted}").fetchone()
    return int(row["total"] if row is not None else 0)


def fetch_recent_rows(conn: sqlite3.Connection, table_name: str, limit: int = 5) -> list[dict[str, Any]]:
    quoted = quote_identifier(table_name)
    try:
        rows = conn.execute(f"SELECT * FROM {quoted} ORDER BY rowid DESC LIMIT ?", (limit,)).fetchall()
    except sqlite3.OperationalError:
        rows = conn.execute(f"SELECT * FROM {quoted} LIMIT ?", (limit,)).fetchall()

    result: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        raw_json = item.get("raw_json")
        if isinstance(raw_json, str):
            try:
                item["raw_json"] = json.loads(raw_json)
            except json.JSONDecodeError:
                pass
        result.append(item)
    return result


def print_rows(title: str, rows: list[dict[str, Any]]) -> None:
    print(title)
    if not rows:
        print("  (nenhum registro)")
        return

    for index, row in enumerate(rows, start=1):
        print(f"  {index}. {json.dumps(row, ensure_ascii=False, default=str)}")


def cmd_db_info() -> int:
    if not DB_PATH.exists():
        print(f"Banco SQLite não encontrado: {DB_PATH}")
        return 0

    with get_connection() as conn:
        tables = list_tables(conn)
        error_table = detect_error_table(conn)

        print(f"Banco SQLite: {DB_PATH}")
        print("Tabelas existentes:")
        if not tables:
            print("  (nenhuma)")
        else:
            for table_name in tables:
                try:
                    count = table_row_count(conn, table_name)
                    print(f"  - {table_name}: {count} registros")
                except sqlite3.Error as exc:
                    print(f"  - {table_name}: erro ao contar registros ({exc})")

        print()
        if table_exists(conn, "opportunities"):
            opportunities = fetch_recent_rows(conn, "opportunities", limit=5)
            print_rows("Últimas 5 oportunidades:", opportunities)
        else:
            print("Últimas 5 oportunidades:")
            print("  (tabela opportunities não encontrada)")

        print()
        if error_table is not None:
            errors = fetch_recent_rows(conn, error_table, limit=5)
            print(f"Últimos 5 erros (tabela: {error_table}):")
            print_rows("", errors)
        else:
            print("Últimos 5 erros:")
            print("  (nenhuma tabela de erros encontrada)")

    return 0


def cmd_clear_simulated() -> int:
    if not DB_PATH.exists():
        print(f"Banco SQLite não encontrado: {DB_PATH}")
        return 1

    with get_connection() as conn:
        if not table_exists(conn, "opportunities"):
            print("Tabela opportunities não encontrada. Nada foi apagado.")
            return 1

        keep_statuses = ("EXECUTED", "EXECUTION_FAILED")
        before = table_row_count(conn, "opportunities")
        simulated_count = conn.execute(
            "SELECT COUNT(*) AS total FROM opportunities WHERE status NOT IN (?, ?)",
            keep_statuses,
        ).fetchone()["total"]

        print("Reset de dados simulados detectado na tabela opportunities.")
        print(f"Registros totais atuais: {before}")
        print(f"Registros que serão apagados: {simulated_count}")
        confirmation = input("Digite YES para apagar os dados simulados: ").strip()
        if confirmation != "YES":
            print("Operação cancelada. Nenhum dado foi apagado.")
            return 1

        conn.execute(
            "DELETE FROM opportunities WHERE status NOT IN (?, ?)",
            keep_statuses,
        )
        conn.commit()
        after = table_row_count(conn, "opportunities")
        print(f"Dados simulados apagados. Restaram {after} registros preservados ({', '.join(keep_statuses)}).")

    return 0


def cmd_clear_errors() -> int:
    if not DB_PATH.exists():
        print(f"Banco SQLite não encontrado: {DB_PATH}")
        return 1

    with get_connection() as conn:
        error_table = detect_error_table(conn)
        if error_table is None:
            print("Nenhuma tabela de erros encontrada. Nada foi apagado.")
            return 1

        print(f"Tabela de erros detectada: {error_table}")
        confirmation = input("Digite YES para apagar apenas os erros desta tabela: ").strip()
        if confirmation != "YES":
            print("Operação cancelada. Nenhum dado foi apagado.")
            return 1

        quoted = quote_identifier(error_table)
        before = table_row_count(conn, error_table)
        conn.execute(f"DELETE FROM {quoted}")
        conn.commit()
        print(f"{before} registros de erro apagados da tabela {error_table}.")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="maintenance.py",
        description="Comandos seguros de manutenção do banco SQLite.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("db-info", help="Mostra tabelas, contagens e registros recentes.")
    subparsers.add_parser("clear-errors", help="Apaga apenas registros da tabela de erros detectada.")
    subparsers.add_parser("clear-simulated", help="Apaga oportunidades simuladas e preserva execuções reais.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "db-info":
        return cmd_db_info()
    if args.command == "clear-errors":
        return cmd_clear_errors()
    if args.command == "clear-simulated":
        return cmd_clear_simulated()

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
