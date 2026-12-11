from __future__ import annotations

import os
from datetime import datetime, timedelta

import pyotp
from growwapi import GrowwAPI

import db


def authenticated_client() -> GrowwAPI:
    api_key = os.getenv("GROWW_API_KEY")
    secret = os.getenv("GROWW_TOTP_SECRET")
    if not api_key or not secret:
        raise RuntimeError("GROWW_API_KEY and GROWW_TOTP_SECRET are required")
    token = GrowwAPI.get_access_token(api_key=api_key, totp=pyotp.TOTP(secret).now())
    return GrowwAPI(token)


def sync_nifty_1m(start: datetime, end: datetime, client: GrowwAPI | None = None) -> dict[str, int | str]:
    if start >= end:
        raise ValueError("start must be before end")
    client = client or authenticated_client()
    cursor = start
    requested = 0
    chunks = 0
    while cursor < end:
        chunk_end = min(cursor + timedelta(days=30), end)
        response = client.get_historical_candles(
            exchange=client.EXCHANGE_NSE,
            segment=client.SEGMENT_CASH,
            groww_symbol="NSE-NIFTY",
            start_time=cursor.strftime("%Y-%m-%d %H:%M:%S"),
            end_time=chunk_end.strftime("%Y-%m-%d %H:%M:%S"),
            candle_interval=client.CANDLE_INTERVAL_MIN_1,
        )
        requested += db.upsert_candles("NSE-NIFTY", response.get("candles", []))
        chunks += 1
        cursor = chunk_end
    return {"symbol": "NSE-NIFTY", "rows": requested, "chunks": chunks}