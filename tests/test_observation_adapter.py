import pytest

from src.monitor_simulator import MonitorState, PoolConfig, poll
from src.observation_adapter import (
    ObservationBatch,
    PoolObservation,
    adapt_observation,
)


def test_maps_successful_reads_without_changing_raw_units():
    batch = ObservationBatch(
        source="fixture",
        block_number=42,
        observed_at=1_800_000_000,
        pools={
            "WETH/USDC": PoolObservation("WETH/USDC", balance_raw=123456789),
        },
    )

    adapted = adapt_observation(batch)

    assert adapted.source == "fixture"
    assert adapted.block_number == 42
    assert adapted.observed_at == 1_800_000_000
    assert adapted.balances_raw == {"WETH/USDC": 123456789}
    assert adapted.read_errors == {}


def test_failed_pool_read_is_not_converted_to_zero():
    batch = ObservationBatch(
        source="fixture",
        block_number=42,
        observed_at=100,
        pools={
            "WETH/USDC": PoolObservation(
                "WETH/USDC", read_error="synthetic read failure"
            ),
        },
    )

    adapted = adapt_observation(batch)

    assert adapted.balances_raw == {}
    assert adapted.read_errors == {
        "WETH/USDC": "synthetic read failure"
    }


def test_missing_expected_pool_is_reported_as_read_error():
    batch = ObservationBatch("fixture", 42, 100, {})

    adapted = adapt_observation(batch, expected_pool_ids=["WETH/USDC"])

    assert adapted.balances_raw == {}
    assert adapted.read_errors["WETH/USDC"] == "Observation missing from batch"


def test_partial_failure_maps_success_and_error_independently():
    batch = ObservationBatch(
        "fixture",
        42,
        100,
        {
            "WETH/USDC": PoolObservation("WETH/USDC", balance_raw=900),
            "WBTC/USDC": PoolObservation("WBTC/USDC", read_error="unavailable"),
        },
    )

    adapted = adapt_observation(batch)

    assert adapted.balances_raw == {"WETH/USDC": 900}
    assert adapted.read_errors == {"WBTC/USDC": "unavailable"}


def test_adapter_output_preserves_stage4_read_failure_behavior():
    config = PoolConfig("WETH/USDC", 0.05, 60)
    state = MonitorState(41, {"WETH/USDC": 500}, {})
    batch = ObservationBatch(
        "fixture",
        42,
        100,
        {
            "WETH/USDC": PoolObservation(
                "WETH/USDC", read_error="synthetic unavailable"
            ),
        },
    )

    adapted = adapt_observation(batch)
    result = poll(
        [config],
        state,
        adapted.observed_at,
        adapted.block_number,
        adapted.balances_raw,
    )

    assert result.pools[0].status == "read_failed"
    assert result.state.previous_balances["WETH/USDC"] == 500


@pytest.mark.parametrize("value", [-1, True, 1.5, "100"])
def test_rejects_invalid_balances(value):
    batch = ObservationBatch(
        "fixture",
        1,
        1,
        {"WETH/USDC": PoolObservation("WETH/USDC", balance_raw=value)},
    )

    with pytest.raises(ValueError):
        adapt_observation(batch)


@pytest.mark.parametrize(
    "observation",
    [
        PoolObservation("WETH/USDC"),
        PoolObservation(
            "WETH/USDC", balance_raw=10, read_error="also failed"
        ),
    ],
)
def test_requires_exactly_one_of_balance_or_read_error(observation):
    batch = ObservationBatch("fixture", 1, 1, {"WETH/USDC": observation})

    with pytest.raises(ValueError):
        adapt_observation(batch)


def test_rejects_pool_key_mismatch():
    batch = ObservationBatch(
        "fixture",
        1,
        1,
        {"WETH/USDC": PoolObservation("OTHER", balance_raw=10)},
    )

    with pytest.raises(ValueError):
        adapt_observation(batch)


@pytest.mark.parametrize(
    "field_values",
    [
        ("", 1, 1),
        ("fixture", -1, 1),
        ("fixture", 1, True),
    ],
)
def test_rejects_invalid_batch_metadata(field_values):
    source, block_number, observed_at = field_values
    batch = ObservationBatch(source, block_number, observed_at, {})

    with pytest.raises(ValueError):
        adapt_observation(batch)


@pytest.mark.parametrize(
    "expected_pool_ids",
    [
        "WETH/USDC",
        b"WETH/USDC",
        7,
        [""],
        [None],
        ["pool-a", "pool-a"],
    ],
)
def test_rejects_invalid_expected_pool_id_collections(expected_pool_ids):
    batch = ObservationBatch("fixture", 42, 100, {})
    with pytest.raises(ValueError, match="expected_pool_ids|expected pool id"):
        adapt_observation(batch, expected_pool_ids=expected_pool_ids)


def test_expected_pool_ids_accepts_a_generator():
    batch = ObservationBatch("fixture", 42, 100, {})
    expected = (pool_id for pool_id in ("pool-a", "pool-b"))

    adapted = adapt_observation(batch, expected_pool_ids=expected)

    assert adapted.read_errors == {
        "pool-a": "Observation missing from batch",
        "pool-b": "Observation missing from batch",
    }
