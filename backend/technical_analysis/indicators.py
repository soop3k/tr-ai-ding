"""Versioned Decimal-based indicator implementations with explicit warm-up results."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Callable, Mapping, Sequence


@dataclass(frozen=True, slots=True)
class Candle:
    open_time: datetime
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal | None

    def __post_init__(self) -> None:
        if self.open_time.tzinfo is None or self.open_time.utcoffset() is None:
            raise ValueError("open_time must be timezone-aware")
        if self.high < self.low or (self.volume is not None and self.volume < 0):
            raise ValueError("candle high/low or volume is invalid")


@dataclass(frozen=True, slots=True)
class Point:
    timestamp: datetime
    value: Decimal | None
    components: Mapping[str, Decimal | datetime | None]


@dataclass(frozen=True, slots=True)
class IndicatorResult:
    key: str
    algorithm_version: str
    status: str
    parameters: Mapping[str, int]
    unit: str
    values: tuple[Point, ...]


@dataclass(frozen=True, slots=True)
class IndicatorSpec:
    key: str
    algorithm_version: str
    defaults: Mapping[str, int]
    parameter_bounds: Mapping[str, tuple[int, int]]
    unit: str
    calculator: Callable[[Sequence[Candle], Mapping[str, int]], tuple[Point, ...]]


def _rolling(values: Sequence[Decimal], period: int) -> list[Decimal]:
    return [
        sum(values[index - period + 1 : index + 1], Decimal(0)) / period
        for index in range(period - 1, len(values))
    ]


def _ema(values: Sequence[Decimal], period: int) -> list[Decimal | None]:
    output: list[Decimal | None] = [None] * len(values)
    if len(values) < period:
        return output
    current = sum(values[:period], Decimal(0)) / period
    output[period - 1] = current
    alpha = Decimal(2) / Decimal(period + 1)
    for index in range(period, len(values)):
        current = (values[index] - current) * alpha + current
        output[index] = current
    return output


def _points(candles: Sequence[Candle], values: Sequence[Decimal | None]) -> tuple[Point, ...]:
    return tuple(
        Point(candle.open_time, value, {})
        for candle, value in zip(candles, values)
        if value is not None
    )


def _sma(candles: Sequence[Candle], params: Mapping[str, int]) -> tuple[Point, ...]:
    period = params["period"]
    values = [c.close for c in candles]
    return tuple(
        Point(candles[i].open_time, value, {})
        for i, value in enumerate(_rolling(values, period), period - 1)
    )


def _ema_calc(candles: Sequence[Candle], params: Mapping[str, int]) -> tuple[Point, ...]:
    return _points(candles, _ema([c.close for c in candles], params["period"]))


def _rsi(candles: Sequence[Candle], params: Mapping[str, int]) -> tuple[Point, ...]:
    period = params["period"]
    changes = [candles[i].close - candles[i - 1].close for i in range(1, len(candles))]
    gains = [max(change, Decimal(0)) for change in changes]
    losses = [max(-change, Decimal(0)) for change in changes]
    if len(changes) < period:
        return ()
    avg_gain = sum(gains[:period], Decimal(0)) / period
    avg_loss = sum(losses[:period], Decimal(0)) / period
    result: list[Point] = []
    for change_index in range(period - 1, len(changes)):
        if change_index >= period:
            avg_gain = (avg_gain * (period - 1) + gains[change_index]) / period
            avg_loss = (avg_loss * (period - 1) + losses[change_index]) / period
        value = (
            Decimal(50)
            if avg_gain == avg_loss == 0
            else (
                Decimal(100)
                if avg_loss == 0
                else Decimal(100) - Decimal(100) / (1 + avg_gain / avg_loss)
            )
        )
        result.append(Point(candles[change_index + 1].open_time, value, {}))
    return tuple(result)


def _macd(candles: Sequence[Candle], params: Mapping[str, int]) -> tuple[Point, ...]:
    closes = [c.close for c in candles]
    fast = _ema(closes, params["fast_period"])
    slow = _ema(closes, params["slow_period"])
    line = [a - b if a is not None and b is not None else None for a, b in zip(fast, slow)]
    first = next((index for index, value in enumerate(line) if value is not None), len(line))
    signal_values = _ema(
        [value for value in line[first:] if value is not None], params["signal_period"]
    )
    output = []
    for offset, value in enumerate(line[first:]):
        signal = signal_values[offset]
        if value is not None:
            output.append(
                Point(
                    candles[first + offset].open_time,
                    value,
                    {
                        "macd": value,
                        "signal": signal,
                        "histogram": value - signal if signal is not None else None,
                    },
                )
            )
    return tuple(output)


def _atr(candles: Sequence[Candle], params: Mapping[str, int]) -> tuple[Point, ...]:
    if not candles:
        return ()
    true_ranges = [candles[0].high - candles[0].low]
    for previous, candle in zip(candles, candles[1:]):
        true_ranges.append(
            max(
                candle.high - candle.low,
                abs(candle.high - previous.close),
                abs(candle.low - previous.close),
            )
        )
    period = params["period"]
    if len(true_ranges) < period:
        return ()
    smoothed_atr = sum(true_ranges[:period], Decimal(0)) / period
    output = [Point(candles[period - 1].open_time, smoothed_atr, {})]
    for index in range(period, len(candles)):
        smoothed_atr = (smoothed_atr * (period - 1) + true_ranges[index]) / period
        output.append(Point(candles[index].open_time, smoothed_atr, {}))
    return tuple(output)


def _volume(
    candles: Sequence[Candle], params: Mapping[str, int], relative: bool
) -> tuple[Point, ...]:
    period = params["period"]
    if any(c.volume is None for c in candles):
        return ()
    volumes = [c.volume for c in candles if c.volume is not None]
    means = _rolling(volumes, period)
    output = []
    for index, mean in enumerate(means, period - 1):
        if relative and mean == 0:
            continue
        value = volumes[index] / mean if relative else mean
        output.append(Point(candles[index].open_time, value, {}))
    return tuple(output)


def _volume_mean(c: Sequence[Candle], p: Mapping[str, int]) -> tuple[Point, ...]:
    return _volume(c, p, False)


def _relative_volume(c: Sequence[Candle], p: Mapping[str, int]) -> tuple[Point, ...]:
    return _volume(c, p, True)


def _support_resistance(candles: Sequence[Candle], params: Mapping[str, int]) -> tuple[Point, ...]:
    lookback = params["lookback"]
    start = max(0, len(candles) - lookback)
    window = candles[start:]
    highs: list[int] = []
    lows: list[int] = []
    for index in range(2, len(window) - 2):
        high = window[index].high
        low = window[index].low
        if all(
            high >= window[neighbor].high
            for neighbor in (*range(index - 2, index), *range(index + 1, index + 3))
        ) and any(
            high > window[neighbor].high
            for neighbor in (*range(index - 2, index), *range(index + 1, index + 3))
        ):
            highs.append(index)
        if all(
            low <= window[neighbor].low
            for neighbor in (*range(index - 2, index), *range(index + 1, index + 3))
        ) and any(
            low < window[neighbor].low
            for neighbor in (*range(index - 2, index), *range(index + 1, index + 3))
        ):
            lows.append(index)
    # Collapse adjacent equal pivot plateaus to their earliest candle.
    highs = [index for index in highs if index == 0 or window[index - 1].high != window[index].high]
    lows = [index for index in lows if index == 0 or window[index - 1].low != window[index].low]
    if not highs and not lows:
        return ()
    latest_close = window[-1].close
    supports = [index for index in lows if window[index].low <= latest_close]
    resistances = [index for index in highs if window[index].high >= latest_close]
    support = max(supports, key=lambda i: window[i].low, default=None)
    resistance = min(resistances, key=lambda i: window[i].high, default=None)
    timestamp = window[-1].open_time
    return (
        Point(
            timestamp,
            None,
            {
                "support": window[support].low if support is not None else None,
                "support_timestamp": window[support].open_time if support is not None else None,
                "resistance": window[resistance].high if resistance is not None else None,
                "resistance_timestamp": window[resistance].open_time
                if resistance is not None
                else None,
            },
        ),
    )


_BOUNDS = {
    "period": (2, 500),
    "fast_period": (2, 100),
    "slow_period": (3, 500),
    "signal_period": (2, 100),
    "lookback": (5, 500),
}


def _spec(
    key: str,
    defaults: Mapping[str, int],
    bounds: Mapping[str, tuple[int, int]],
    unit: str,
    calc: Callable[[Sequence[Candle], Mapping[str, int]], tuple[Point, ...]],
) -> IndicatorSpec:
    return IndicatorSpec(key, "1.0.0", defaults, bounds, unit, calc)


registry: Mapping[str, IndicatorSpec] = {
    "sma": _spec("sma", {"period": 20}, {"period": _BOUNDS["period"]}, "price", _sma),
    "sma_50": _spec("sma_50", {"period": 50}, {"period": _BOUNDS["period"]}, "price", _sma),
    "ema": _spec("ema", {"period": 20}, {"period": _BOUNDS["period"]}, "price", _ema_calc),
    "ema_50": _spec("ema_50", {"period": 50}, {"period": _BOUNDS["period"]}, "price", _ema_calc),
    "rsi": _spec("rsi", {"period": 14}, {"period": _BOUNDS["period"]}, "percent", _rsi),
    "macd": _spec(
        "macd",
        {"fast_period": 12, "slow_period": 26, "signal_period": 9},
        {key: _BOUNDS[key] for key in ("fast_period", "slow_period", "signal_period")},
        "price",
        _macd,
    ),
    "atr": _spec("atr", {"period": 14}, {"period": _BOUNDS["period"]}, "price", _atr),
    "volume_mean": _spec(
        "volume_mean", {"period": 20}, {"period": _BOUNDS["period"]}, "volume", _volume_mean
    ),
    "relative_volume": _spec(
        "relative_volume", {"period": 20}, {"period": _BOUNDS["period"]}, "ratio", _relative_volume
    ),
    "support_resistance": _spec(
        "support_resistance",
        {"lookback": 50},
        {"lookback": _BOUNDS["lookback"]},
        "price",
        _support_resistance,
    ),
}


def get_indicator(key: str) -> IndicatorSpec:
    try:
        return registry[key]
    except KeyError:
        raise KeyError(f"unsupported indicator: {key}") from None


def calculate(
    key: str, candles: Sequence[Candle], parameters: Mapping[str, int] | None = None
) -> IndicatorResult:
    spec = get_indicator(key)
    params = dict(spec.defaults)
    supplied = dict(parameters or {})
    unknown = supplied.keys() - params.keys()
    if unknown:
        raise ValueError(f"unknown parameters: {', '.join(sorted(unknown))}")
    params.update(supplied)
    for name, value in params.items():
        minimum, maximum = spec.parameter_bounds[name]
        if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
            raise ValueError(f"{name} must be an integer between {minimum} and {maximum}")
    if key == "macd" and params["fast_period"] >= params["slow_period"]:
        raise ValueError("fast_period must be less than slow_period")
    ordered = tuple(candles)
    if any(left.open_time >= right.open_time for left, right in zip(ordered, ordered[1:])):
        raise ValueError("candles must be strictly ordered by open_time")
    volume_indicator = key in {"volume_mean", "relative_volume"}
    values = (
        ()
        if volume_indicator and any(candle.volume is None for candle in ordered)
        else spec.calculator(ordered, params)
    )
    status = "available" if values else "insufficient_data"
    return IndicatorResult(key, spec.algorithm_version, status, params, spec.unit, values)
