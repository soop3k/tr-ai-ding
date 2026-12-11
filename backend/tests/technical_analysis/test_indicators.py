from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from technical_analysis import Candle, calculate, get_indicator, registry

pytestmark = pytest.mark.unit


def candles(closes: list[int], volumes: list[int] | None = None) -> tuple[Candle, ...]:
    volumes = volumes or [100] * len(closes)
    start = datetime(2024, 1, 1, tzinfo=UTC)
    return tuple(
        Candle(
            open_time=start + timedelta(days=index),
            high=D(value + 1),
            low=D(value - 1),
            close=D(value),
            volume=D(volumes[index]),
        )
        for index, value in enumerate(closes)
    )


def test_registry_exposes_versioned_defaults_and_bounds() -> None:
    assert {key: spec.defaults for key, spec in registry.items()} == {
        "sma": {"period": 20},
        "sma_50": {"period": 50},
        "ema": {"period": 20},
        "ema_50": {"period": 50},
        "rsi": {"period": 14},
        "macd": {"fast_period": 12, "slow_period": 26, "signal_period": 9},
        "atr": {"period": 14},
        "volume_mean": {"period": 20},
        "relative_volume": {"period": 20},
        "support_resistance": {"lookback": 50},
    }
    assert all(spec.algorithm_version for spec in registry.values())
    assert get_indicator("sma").parameter_bounds["period"] == (2, 500)


def test_sma_requires_a_full_window_and_uses_arithmetic_mean() -> None:
    result = calculate("sma", candles([1, 2, 3, 4]), {"period": 3})
    assert result.status == "available"
    assert [point.value for point in result.values] == [D(2), D(3)]
    assert calculate("sma", candles([1, 2]), {"period": 3}).status == "insufficient_data"


def test_ema_is_seeded_by_first_full_window_sma() -> None:
    result = calculate("ema", candles([1, 2, 3, 4]), {"period": 3})
    assert [point.value for point in result.values] == [D(2), D(3)]


@pytest.mark.parametrize(("preset", "base"), [("sma_50", "sma"), ("ema_50", "ema")])
def test_fifty_period_presets_reuse_the_same_bounded_algorithms(preset: str, base: str) -> None:
    sample = candles(list(range(1, 52)))
    result = calculate(preset, sample)
    assert result.key == preset
    assert result.parameters == {"period": 50}
    assert result.algorithm_version == get_indicator(base).algorithm_version
    assert result.values == calculate(base, sample, {"period": 50}).values
    assert [point.value for point in result.values] == [D("25.5"), D("26.5")]
    assert calculate(preset, sample[:49]).status == "insufficient_data"
    override = calculate(preset, sample, {"period": 3})
    assert override.values == calculate(base, sample, {"period": 3}).values
    with pytest.raises(ValueError, match="period"):
        calculate(preset, sample, {"period": 501})


def test_wilder_rsi_reference_vector_and_flat_series() -> None:
    result = calculate("rsi", candles([1, 2, 3, 2, 3]), {"period": 2})
    assert [point.value for point in result.values] == [D(100), D(50), D(75)]
    flat = calculate("rsi", candles([7, 7, 7]), {"period": 2})
    assert flat.values[-1].value == D(50)


def test_macd_uses_sma_seeded_emas_and_delays_signal_warmup() -> None:
    result = calculate(
        "macd",
        candles([1, 2, 3, 4, 5, 6]),
        {"fast_period": 2, "slow_period": 3, "signal_period": 2},
    )
    assert len(result.values) == 4
    assert result.values[0].timestamp == candles([1, 2, 3, 4, 5, 6])[2].open_time
    assert result.values[0].components["signal"] is None
    assert result.values[1].components["signal"] is not None


def test_wilder_atr_and_volume_mean_relative_volume() -> None:
    sample = candles([10, 12, 11, 13], [2, 4, 6, 8])
    atr = calculate("atr", sample, {"period": 2})
    assert atr.values[0].value == D("2.5")
    mean = calculate("volume_mean", sample, {"period": 2})
    relative = calculate("relative_volume", sample, {"period": 2})
    assert mean.values[-1].value == D(7)
    assert relative.values[-1].value == D(8) / D(7)


def test_support_resistance_uses_two_sided_pivots_and_earliest_tied_plateau() -> None:
    sample = list(candles([1, 2, 5, 5, 3, 2, 1, 2, 4, 2, 1]))
    sample[-1] = Candle(sample[-1].open_time, D(6), D(5), D("5.5"), sample[-1].volume)
    result = calculate("support_resistance", sample, {"lookback": 11})
    assert result.status == "available"
    assert result.values[-1].components["resistance"] == D(6)
    assert result.values[-1].components["resistance_timestamp"] == sample[2].open_time


def test_invalid_bounds_and_macd_order_are_rejected() -> None:
    with pytest.raises(ValueError, match="period"):
        calculate("sma", candles([1, 2, 3]), {"period": 1})
    with pytest.raises(ValueError, match="fast_period"):
        calculate(
            "macd", candles([1, 2, 3]), {"fast_period": 4, "slow_period": 3, "signal_period": 2}
        )
    with pytest.raises(KeyError):
        calculate("unknown", candles([1, 2, 3]))


def test_zero_volume_mean_is_explicitly_unavailable() -> None:
    result = calculate("relative_volume", candles([1, 2, 3], [0, 0, 0]), {"period": 2})
    assert result.status == "insufficient_data"
    assert result.values == ()
