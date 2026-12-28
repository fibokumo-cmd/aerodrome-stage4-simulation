import pytest

from src.monitor_simulator import (
    MonitorState,
    PoolConfig,
    poll,
)


CONFIG = PoolConfig(
    name="WETH/USDC",
    threshold_fraction=0.05,
    cooldown_seconds=60,
)


def run(state, block, now, balance, delivery=None):
    deliveries = {} if delivery is None else {
        "WETH/USDC": delivery
    }
    return poll(
        [CONFIG],
        state,
        now,
        block,
        {"WETH/USDC": balance},
        delivery_results=deliveries,
    )


def test_initial_poll_sets_baseline():
    result = run(MonitorState(), 1, 0, 100)

    assert result.pools[0].status == "baseline_set"
    assert result.state.previous_balances["WETH/USDC"] == 100


def test_threshold_crossing_delivers_alert():
    state = MonitorState(1, {"WETH/USDC": 100}, {})
    result = run(state, 2, 60, 106, True)

    assert result.pools[0].status == "alert_delivered"
    assert result.state.last_successful_alert_at["WETH/USDC"] == 60


def test_below_threshold_does_not_alert():
    state = MonitorState(1, {"WETH/USDC": 100}, {})
    result = run(state, 2, 60, 103)

    assert result.pools[0].status == "below_threshold"


def test_cooldown_suppresses_alert():
    state = MonitorState(
        1,
        {"WETH/USDC": 100},
        {"WETH/USDC": 50},
    )
    result = run(state, 2, 70, 106, True)

    assert result.pools[0].status == "cooldown"


def test_failed_delivery_does_not_retry_without_new_threshold_crossing():
    state = MonitorState(1, {"WETH/USDC": 100}, {})

    failed = run(state, 2, 60, 106, False)
    next_poll = run(failed.state, 3, 120, 106, True)

    assert failed.pools[0].status == "delivery_failed"
    assert next_poll.pools[0].status == "below_threshold"
    assert "will not automatically retry" in failed.pools[0].note


def test_missing_balance_retains_previous_baseline():
    state = MonitorState(1, {"WETH/USDC": 100}, {})

    result = poll(
        [CONFIG], state, 60, 2, {}
    )

    assert result.pools[0].status == "read_failed"
    assert result.state.previous_balances["WETH/USDC"] == 100


def test_block_regression_is_rejected():
    state = MonitorState(5, {"WETH/USDC": 100}, {})

    with pytest.raises(ValueError):
        run(state, 4, 60, 106, True)


def test_duplicate_pool_names_are_rejected():
    with pytest.raises(ValueError):
        poll(
            [CONFIG, CONFIG],
            MonitorState(),
            0,
            1,
            {"WETH/USDC": 100},
        )
