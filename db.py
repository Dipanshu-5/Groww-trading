from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any


DEFAULT_DB = Path(__file__).with_name("groww_trading.sqlite3")


def connection() -> sqlite3.Connection:
    database_url = os.getenv("DATABASE_URL", "")
    if database_url.startswith("sqlite:///"):
        path = database_url.removeprefix("sqlite:///")
    else:
        path = str(DEFAULT_DB)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def is_postgres() -> bool:
    return os.getenv("DATABASE_URL", "").startswith(("postgresql://", "postgres://", "postgresql+psycopg://"))


def postgres_connection():
    import psycopg
    from psycopg.rows import dict_row

    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    return psycopg.connect(url, row_factory=dict_row)


@contextmanager
def session():
    conn = postgres_connection() if is_postgres() else connection()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with session() as conn:
        id_type = "SERIAL PRIMARY KEY" if is_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"
        schema = f"""
            CREATE TABLE IF NOT EXISTS instruments (
                groww_symbol TEXT PRIMARY KEY, trading_symbol TEXT NOT NULL,
                underlying TEXT, expiry_date TEXT, strike_price REAL,
                option_type TEXT, lot_size INTEGER, tick_size REAL
            );
            CREATE TABLE IF NOT EXISTS candles_1m (
                symbol TEXT NOT NULL, ts TEXT NOT NULL, open REAL NOT NULL,
                high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL,
                volume INTEGER DEFAULT 0, open_interest INTEGER,
                PRIMARY KEY (symbol, ts)
            );
            CREATE INDEX IF NOT EXISTS candles_symbol_ts ON candles_1m(symbol, ts);
            CREATE TABLE IF NOT EXISTS backtest_runs (
                id {id_type}, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                parameters_json TEXT NOT NULL, metrics_json TEXT NOT NULL,
                no_trade_days_json TEXT NOT NULL DEFAULT '[]'
            );
            CREATE TABLE IF NOT EXISTS backtest_trades (
                id {id_type}, run_id INTEGER NOT NULL,
                payload_json TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES backtest_runs(id)
            );
            CREATE TABLE IF NOT EXISTS live_audit (
                id {id_type}, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                mode TEXT NOT NULL, event_type TEXT NOT NULL, payload_json TEXT NOT NULL
            );
            """
        if is_postgres():
            with conn.cursor() as cursor:
                for statement in schema.split(";"):
                    if statement.strip():
                        cursor.execute(statement)
        else:
            conn.executescript(schema)


def save_run(parameters: dict[str, Any], metrics: dict[str, Any], trades: list[dict[str, Any]], no_trade_days: list[str]) -> int:
    with session() as conn:
        placeholder = "%s" if is_postgres() else "?"
        cursor = conn.execute(
            f"INSERT INTO backtest_runs(parameters_json, metrics_json, no_trade_days_json) VALUES ({placeholder}, {placeholder}, {placeholder})" + (" RETURNING id" if is_postgres() else ""),
            (json.dumps(parameters), json.dumps(metrics), json.dumps(no_trade_days)),
        )
        run_id = int(cursor.fetchone()["id"] if is_postgres() else cursor.lastrowid)
        trade_placeholder = "%s" if is_postgres() else "?"
        conn.executemany(
            f"INSERT INTO backtest_trades(run_id, payload_json) VALUES ({trade_placeholder}, {trade_placeholder})",
            [(run_id, json.dumps(trade)) for trade in trades],
        )
        return run_id


def upsert_candles(symbol: str, candles: list[list[Any]]) -> int:
    rows = []
    for candle in candles:
        if len(candle) < 5:
            continue
        rows.append((symbol, str(candle[0]), candle[1], candle[2], candle[3], candle[4], candle[5] if len(candle) > 5 else 0, candle[6] if len(candle) > 6 else None))
    with session() as conn:
        placeholder = "%s" if is_postgres() else "?"
        conn.executemany(
            f"""INSERT INTO candles_1m(symbol, ts, open, high, low, close, volume, open_interest)
               VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
               ON CONFLICT(symbol, ts) DO UPDATE SET open=excluded.open, high=excluded.high,
               low=excluded.low, close=excluded.close, volume=excluded.volume, open_interest=excluded.open_interest""",
            rows,
        )
    return len(rows)


def latest_run() -> dict[str, Any] | None:
    with session() as conn:
        run = conn.execute("SELECT * FROM backtest_runs ORDER BY id DESC LIMIT 1").fetchone()
        if not run:
            return None
        placeholder = "%s" if is_postgres() else "?"
        rows = conn.execute(f"SELECT payload_json FROM backtest_trades WHERE run_id = {placeholder} ORDER BY id", (run["id"],)).fetchall()
    return {
        "id": run["id"],
        "parameters": json.loads(run["parameters_json"]),
        "metrics": json.loads(run["metrics_json"]),
        "no_trade_days": json.loads(run["no_trade_days_json"]),
        "trades": [json.loads(row["payload_json"]) for row in rows],
    }