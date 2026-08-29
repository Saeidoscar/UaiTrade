from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Setup:
    signal: bool
    reason: str
    box_high: float | None = None
    box_low: float | None = None
    entry: float | None = None
    stop: float | None = None
    target: float | None = None
    risk_r: float | None = None


def _closed(candles: list[list[Any]]) -> list[list[Any]]:
    # The exchange returns the current in-progress candle last.
    return candles[:-1] if len(candles) > 1 else candles


def _ema(values: list[float], period: int) -> float:
    alpha = 2 / (period + 1)
    result = values[0]
    for value in values[1:]:
        result = alpha * value + (1 - alpha) * result
    return result


def find_long_setup(
    weekly: list[list[Any]],
    four_hour: list[list[Any]],
    target_r: float = 4.0,
    lookback_weeks: int = 12,
) -> Setup:
    weekly = _closed(weekly)
    four_hour = _closed(four_hour)
    if len(weekly) < max(lookback_weeks + 1, 21) or len(four_hour) < 205:
        return Setup(False, "Not enough closed candles for weekly box and 4h regime.")

    box = weekly[-lookback_weeks:]
    box_high = max(float(candle[2]) for candle in box)
    box_low = min(float(candle[3]) for candle in box)
    closes_w = [float(candle[4]) for candle in weekly]
    closes_4h = [float(candle[4]) for candle in four_hour]
    weekly_ema20 = _ema(closes_w, 20)
    ema50 = _ema(closes_4h[-200:], 50)
    ema200 = _ema(closes_4h, 200)
    latest_weekly_close = closes_w[-1]
    latest = four_hour[-1]
    latest_close = float(latest[4])
    latest_volume = float(latest[5])
    avg_volume = sum(float(candle[5]) for candle in four_hour[-21:-1]) / 20

    if latest_weekly_close <= weekly_ema20:
        return Setup(False, "Weekly bullish regime is not confirmed.")
    if latest_close <= ema200 or ema50 <= ema200:
        return Setup(False, "4h trend filter is not bullish.")
    if latest_close <= box_high:
        return Setup(False, "BTC has not confirmed a close above the weekly box high.")
    if latest_volume < avg_volume * 1.1:
        return Setup(False, "Breakout volume is below the 1.1x confirmation threshold.")

    atr_proxy = sum(
        float(candle[2]) - float(candle[3]) for candle in four_hour[-15:-1]
    ) / 14
    entry = latest_close
    stop = box_high - 0.25 * atr_proxy
    stop_distance = entry - stop
    if stop_distance <= 0:
        return Setup(False, "Invalid stop geometry.")
    risk_r = stop_distance / entry
    if risk_r < 0.008 or risk_r > 0.04:
        return Setup(False, "Stop distance is outside the 0.8%–4.0% rule.")
    target = entry + stop_distance * target_r
    return Setup(
        True,
        "Long weekly-box breakout confirmed by 4h bullish trend and volume.",
        box_high=box_high,
        box_low=box_low,
        entry=entry,
        stop=stop,
        target=target,
        risk_r=risk_r,
    )
