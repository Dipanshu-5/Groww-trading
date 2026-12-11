from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from math import inf
from typing import Iterable


IST = "Asia/Kolkata"
LOT_SIZE = 65
TICK_SIZE = Decimal("0.05")


@dataclass(frozen=True)
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int = 0
    open_interest: int | None = None


@dataclass(frozen=True)
class StrategyConfig:
    timeframe: int = 5
    start_time: time = time(9, 30)
    cutoff_time: time = time(14, 30)
    square_off_time: time = time(15, 0)
    fixed_slippage_points: float = 0.10
    lot_size: int = LOT_SIZE
    brokerage_per_order: float = 20.0
    stt_rate: float = 0.001
    exchange_rate: float = 0.0003503
    sebi_rate: float = 0.000001
    stamp_rate: float = 0.00003
    gst_rate: float = 0.18


@dataclass
class Trade:
    trade_id: int
    trade_date: str
    direction: str
    cross_number: int
    entry_time: datetime
    exit_time: datetime
    spot_entry: float
    spot_exit: float
    option_entry_raw: float
    option_exit_raw: float
    option_entry: float
    option_exit: float
    expiry_date: str
    dte: int
    exit_reason: str
    execution_mode: str
    gross_pnl: float
    slippage_cost: float
    charges: dict[str, float]
    net_pnl: float
    is_whipsaw: bool
    candles: list[Candle] = field(default_factory=list)
    ema9: list[float | None] = field(default_factory=list)
    ema21: list[float | None] = field(default_factory=list)


def resample_anchored(candles: Iterable[Candle], timeframe: int) -> list[Candle]:
    """Resample 1m candles into exchange-session buckets anchored at 09:15."""
    if timeframe not in (5, 15, 30):
        raise ValueError("timeframe must be 5, 15, or 30 minutes")
    ordered = sorted(candles, key=lambda candle: candle.timestamp)
    buckets: dict[datetime, list[Candle]] = {}
    for candle in ordered:
        session_open = candle.timestamp.replace(hour=9, minute=15, second=0, microsecond=0)
        elapsed = int((candle.timestamp - session_open).total_seconds() // 60)
        bucket_start = session_open + timedelta(minutes=(elapsed // timeframe) * timeframe)
        buckets.setdefault(bucket_start, []).append(candle)
    result = []
    for bucket_start in sorted(buckets):
        bucket = buckets[bucket_start]
        result.append(Candle(
            timestamp=bucket_start,
            open=bucket[0].open,
            high=max(candle.high for candle in bucket),
            low=min(candle.low for candle in bucket),
            close=bucket[-1].close,
            volume=sum(candle.volume for candle in bucket),
        ))
    return result


def ema(values: list[float], period: int) -> list[float | None]:
    if len(values) < period:
        return [None] * len(values)
    result: list[float | None] = [None] * (period - 1)
    current = sum(values[:period]) / period
    result.append(current)
    alpha = 2 / (period + 1)
    for value in values[period:]:
        current = (value - current) * alpha + current
        result.append(current)
    return result


def cross_signal(previous_fast: float | None, previous_slow: float | None, fast: float | None, slow: float | None) -> str | None:
    if None in (previous_fast, previous_slow, fast, slow):
        return None
    if previous_fast <= previous_slow and fast > slow:
        return "CE"
    if previous_fast >= previous_slow and fast < slow:
        return "PE"
    return None


def round_tick(value: float, direction: str) -> float:
    amount = Decimal(str(value)) / TICK_SIZE
    rounding = ROUND_CEILING if direction == "buy" else ROUND_FLOOR
    return float((amount.to_integral_value(rounding=rounding) * TICK_SIZE).quantize(TICK_SIZE))


def slippage_fill(raw_price: float, side: str, config: StrategyConfig) -> float:
    adjustment = raw_price * 0.005 + config.fixed_slippage_points
    if side == "buy":
        return round_tick(raw_price + adjustment, "buy")
    return max(float(TICK_SIZE), round_tick(raw_price - adjustment, "sell"))


def calculate_costs(entry: float, exit: float, quantity: int, config: StrategyConfig) -> tuple[float, dict[str, float]]:
    buy_turnover = entry * quantity
    sell_turnover = exit * quantity
    turnover = buy_turnover + sell_turnover
    charges = {
        "brokerage": config.brokerage_per_order * 2,
        "stt": sell_turnover * config.stt_rate,
        "exchange": turnover * config.exchange_rate,
        "sebi": turnover * config.sebi_rate,
        "stamp_duty": buy_turnover * config.stamp_rate,
    }
    charges["gst"] = (charges["brokerage"] + charges["exchange"] + charges["sebi"]) * config.gst_rate
    charges["total"] = sum(charges.values())
    return charges["total"], charges


def metrics(trades: list[Trade]) -> dict[str, float | int | None]:
    if not trades:
        return {"trades": 0, "win_rate": 0.0, "gross_pnl": 0.0, "net_pnl": 0.0, "profit_factor": None, "payoff_ratio": None, "expectancy": 0.0, "max_drawdown": 0.0, "max_drawdown_pct": 0.0}
    net_values = [trade.net_pnl for trade in trades]
    wins = [value for value in net_values if value > 0]
    losses = [abs(value) for value in net_values if value < 0]
    gross = sum(trade.gross_pnl for trade in trades)
    net = sum(net_values)
    equity = peak = drawdown = 0.0
    drawdown_pct = 0.0
    for value in net_values:
        equity += value
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
        drawdown_pct = max(drawdown_pct, ((peak - equity) / peak * 100) if peak else 0.0)
    return {
        "trades": len(trades),
        "win_rate": len(wins) / len(trades) * 100,
        "gross_pnl": gross,
        "net_pnl": net,
        "profit_factor": sum(wins) / sum(losses) if losses else (inf if wins else None),
        "payoff_ratio": sum(wins) / len(wins) / (sum(losses) / len(losses)) if wins and losses else None,
        "expectancy": net / len(trades),
        "max_drawdown": drawdown,
        "max_drawdown_pct": drawdown_pct,
    }