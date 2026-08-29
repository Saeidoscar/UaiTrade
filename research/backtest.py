from __future__ import annotations

from dataclasses import asdict, dataclass
from math import isfinite
from typing import Any


@dataclass(frozen=True)
class BacktestTrade:
    entry_index: int
    exit_index: int
    entry: float
    stop: float
    target: float
    result_r: float
    exit_reason: str


@dataclass(frozen=True)
class BacktestMetrics:
    candles: int
    trades: int
    wins: int
    losses: int
    win_rate_pct: float
    avg_r: float
    expectancy_r: float
    total_r: float
    return_pct: float
    apr_estimate_pct: float | None
    apr_confidence: str
    parameters: dict[str, Any]
    trades_detail: list[dict[str, Any]]


def _close(candle: list[Any]) -> float:
    return float(candle[4])


def _ema(values: list[float], period: int) -> float:
    alpha = 2 / (period + 1)
    result = values[0]
    for value in values[1:]:
        result = alpha * value + (1 - alpha) * result
    return result


def backtest_long_breakout(
    candles: list[list[Any]],
    *,
    box_length: int = 42,
    volume_multiple: float = 1.1,
    target_r: float = 4.0,
    risk_pct: float = 0.5,
) -> BacktestMetrics:
    """Run a simple non-lookahead 4h long-breakout backtest."""
    if len(candles) < max(box_length + 205, 230):
        return _empty_metrics(
            len(candles), box_length, volume_multiple, target_r, "insufficient_sample"
        )

    closes = [_close(candle) for candle in candles]
    trades: list[BacktestTrade] = []
    i = max(box_length, 200)
    while i < len(candles) - 1:
        box = candles[i - box_length:i]
        box_high = max(float(c[2]) for c in box)
        close = closes[i]
        volume = float(candles[i][5])
        avg_volume = sum(float(c[5]) for c in candles[i - 20:i]) / 20
        ema50 = _ema(closes[i - 50:i + 1], 50)
        ema200 = _ema(closes[i - 200:i + 1], 200)
        if (
            close <= box_high
            or volume < avg_volume * volume_multiple
            or close <= ema50
            or ema50 <= ema200
        ):
            i += 1
            continue

        atr_proxy = sum(
            float(c[2]) - float(c[3]) for c in candles[i - 14:i]
        ) / 14
        entry = close
        stop = box_high - atr_proxy * 0.25
        distance = entry - stop
        if distance <= 0 or distance / entry < 0.008 or distance / entry > 0.04:
            i += 1
            continue
        target = entry + distance * target_r

        exit_index = len(candles) - 1
        result_r = 0.0
        exit_reason = "open_at_end"
        for j in range(i + 1, len(candles)):
            high = float(candles[j][2])
            low = float(candles[j][3])
            if low <= stop:
                exit_index, result_r, exit_reason = j, -1.0, "stop"
                break
            if high >= target:
                exit_index, result_r, exit_reason = j, target_r, "target"
                break
        if exit_reason == "open_at_end":
            break
        trades.append(
            BacktestTrade(i, exit_index, entry, stop, target, result_r, exit_reason)
        )
        i = exit_index + 1

    return _metrics(
        len(candles), trades, box_length, volume_multiple, target_r, risk_pct
    )


def calibrate_strategy(candles: list[list[Any]], risk_pct: float = 0.5) -> dict[str, Any]:
    """Bounded parameter search; this is calibration, not autonomous ML."""
    candidates: list[BacktestMetrics] = []
    for box_length in (28, 42, 56):
        for volume_multiple in (1.0, 1.1, 1.2):
            for target_r in (3.0, 4.0, 5.0):
                candidates.append(
                    backtest_long_breakout(
                        candles,
                        box_length=box_length,
                        volume_multiple=volume_multiple,
                        target_r=target_r,
                        risk_pct=risk_pct,
                    )
                )
    eligible = [item for item in candidates if item.trades >= 10]
    best = max(eligible or candidates, key=lambda item: (item.expectancy_r, item.total_r))
    return {
        "method": "bounded_parameter_calibration",
        "warning": "Calibration can overfit historical candles; validate on unseen data.",
        "best": asdict(best),
        "tested_combinations": len(candidates),
        "eligible_combinations": len(eligible),
    }


def _empty_metrics(
    candles: int,
    box_length: int,
    volume_multiple: float,
    target_r: float,
    confidence: str,
) -> BacktestMetrics:
    return BacktestMetrics(
        candles, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, None, confidence,
        {"box_length": box_length, "volume_multiple": volume_multiple, "target_r": target_r},
        [],
    )


def _metrics(
    candle_count: int,
    trades: list[BacktestTrade],
    box_length: int,
    volume_multiple: float,
    target_r: float,
    risk_pct: float,
) -> BacktestMetrics:
    wins = sum(1 for trade in trades if trade.result_r > 0)
    losses = sum(1 for trade in trades if trade.result_r < 0)
    total_r = sum(trade.result_r for trade in trades)
    avg_r = total_r / len(trades) if trades else 0.0
    return_pct = sum(trade.result_r * risk_pct for trade in trades)
    years = candle_count / (6 * 365)
    apr = None
    confidence = "insufficient_sample"
    if len(trades) >= 30 and years > 0:
        equity_multiple = max(0.01, 1 + return_pct / 100)
        apr = ((equity_multiple ** (1 / years)) - 1) * 100
        if isfinite(apr):
            confidence = "historical_estimate_only"
        else:
            apr = None
    return BacktestMetrics(
        candle_count,
        len(trades),
        wins,
        losses,
        (wins / len(trades) * 100) if trades else 0.0,
        round(avg_r, 4),
        round(avg_r, 4),
        round(total_r, 4),
        round(return_pct, 4),
        round(apr, 4) if apr is not None else None,
        confidence,
        {"box_length": box_length, "volume_multiple": volume_multiple, "target_r": target_r},
        [asdict(trade) for trade in trades],
    )
