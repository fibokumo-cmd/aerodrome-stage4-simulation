import pytest

from src.alert_contract import AlertIntent
from src.monitor_simulator import MonitorState, PoolConfig
from src.observation_adapter import ObservationBatch, PoolObservation
from src.offline_orchestrator import run_offline_cycle
from src.state_store import restore_state


def config():
    return [PoolConfig("pool-a", 0.10, 60)]


def batch(block, at, balance=100, source="fixture"):
    return ObservationBatch(
        source=source,
        block_number=block,
        observed_at=at,
        pools={"pool-a": PoolObservation("pool-a", balance_raw=balance)},
    )


def test_first_cycle_sets_baseline_and_returns_snapshot():
    result = run_offline_cycle(config(), MonitorState(), batch(10, 100))
    assert result.poll_result.pools[0].status == "baseline_set"
    assert result.deliveries == ()
    assert result.state_snapshot["last_block"] == 10
    assert result.state_snapshot["previous_balances"] == {"pool-a": 100}
    assert result.state_snapshot["last_observed_at"] == 100


def test_successful_mock_delivery_creates_valid_record():
    state = MonitorState(previous_balances={"pool-a": 100})
    result = run_offline_cycle(config(), state, batch(11, 110, 120), {"pool-a": True})
    assert result.poll_result.pools[0].status == "alert_delivered"
    assert len(result.deliveries) == 1
    record = result.deliveries[0]
    assert isinstance(record.intent, AlertIntent)
    assert record.result.succeeded is True
    assert record.intent.change_fraction == pytest.approx(0.20)
    assert result.state_snapshot["last_successful_alert_at"] == {"pool-a": 110}


def test_failed_mock_delivery_is_recorded_without_advancing_cooldown():
    state = MonitorState(previous_balances={"pool-a": 100})
    result = run_offline_cycle(config(), state, batch(11, 110, 120), {"pool-a": False})
    assert result.poll_result.pools[0].status == "delivery_failed"
    assert len(result.deliveries) == 1
    assert result.deliveries[0].result.succeeded is False
    assert result.deliveries[0].result.reason
    assert result.state_snapshot["last_successful_alert_at"] == {}


def test_missing_delivery_outcome_suppresses_and_creates_no_attempt():
    state = MonitorState(previous_balances={"pool-a": 100})
    result = run_offline_cycle(config(), state, batch(11, 110, 120))
    assert result.poll_result.pools[0].status == "delivery_suppressed"
    assert result.deliveries == ()


def test_read_error_is_not_converted_to_zero():
    observation = ObservationBatch(
        source="fixture",
        block_number=11,
        observed_at=110,
        pools={"pool-a": PoolObservation("pool-a", read_error="fixture read failure")},
    )
    state = MonitorState(last_block=10, previous_balances={"pool-a": 100})
    result = run_offline_cycle(config(), state, observation)
    assert result.observation.balances_raw == {}
    assert result.observation.read_errors["pool-a"] == "fixture read failure"
    assert result.state_snapshot["previous_balances"] == {"pool-a": 100}
    assert result.poll_result.pools[0].status == "read_failed"


def test_incoming_state_is_not_mutated():
    state = MonitorState(last_block=10, previous_balances={"pool-a": 100}, last_observed_at=100)
    run_offline_cycle(config(), state, batch(11, 110, 105))
    assert state.last_block == 10
    assert state.previous_balances == {"pool-a": 100}
    assert state.last_observed_at == 100


def test_identifiers_are_deterministic_for_same_inputs():
    state = MonitorState(previous_balances={"pool-a": 100})
    first = run_offline_cycle(config(), state, batch(11, 110, 120), {"pool-a": True})
    second = run_offline_cycle(config(), state, batch(11, 110, 120), {"pool-a": True})
    assert first.deliveries[0] == second.deliveries[0]


def test_unknown_pool_delivery_outcome_is_rejected():
    with pytest.raises(ValueError, match="unknown pool"):
        run_offline_cycle(config(), MonitorState(), batch(10, 100), {"pool-x": True})


def test_non_boolean_delivery_outcome_is_rejected():
    with pytest.raises(ValueError, match="booleans"):
        run_offline_cycle(config(), MonitorState(), batch(10, 100), {"pool-a": 1})


def test_event_summaries_remain_context_only():
    state = MonitorState(previous_balances={"pool-a": 100})
    result = run_offline_cycle(
        config(), state, batch(11, 110, 120), {"pool-a": True},
        event_summaries={"pool-a": ("synthetic event",)},
    )
    assert result.poll_result.pools[0].status == "alert_delivered"
    assert "does not prove causation" in result.poll_result.pools[0].note


def test_duplicate_and_stale_blocks_are_rejected():
    state = MonitorState(last_block=10, previous_balances={"pool-a": 100})
    for block in (10, 9):
        with pytest.raises(ValueError, match="strictly advance"):
            run_offline_cycle(config(), state, batch(block, 110, 120))


@pytest.mark.parametrize("threshold", [-0.1, 0, float("nan"), float("inf"), True, "0.1"])
def test_invalid_thresholds_are_rejected(threshold):
    with pytest.raises(ValueError, match="threshold_fraction"):
        run_offline_cycle([PoolConfig("pool-a", threshold, 60)], MonitorState(), batch(1, 100))


@pytest.mark.parametrize("cooldown", [-1, True, 1.5, "60"])
def test_invalid_cooldowns_are_rejected(cooldown):
    with pytest.raises(ValueError, match="cooldown_seconds"):
        run_offline_cycle([PoolConfig("pool-a", 0.1, cooldown)], MonitorState(), batch(1, 100))


@pytest.mark.parametrize("name", ["", " ", None])
def test_invalid_pool_names_are_rejected(name):
    with pytest.raises(ValueError, match="pool names"):
        run_offline_cycle([PoolConfig(name, 0.1, 60)], MonitorState(), batch(1, 100))


@pytest.mark.parametrize("block, timestamp", [(True, 100), (-1, 100), (1.5, 100), (1, True), (1, -1), (1, 1.5)])
def test_invalid_block_or_timestamp_is_rejected(block, timestamp):
    with pytest.raises(ValueError):
        run_offline_cycle(config(), MonitorState(), batch(block, timestamp))


def test_unconfigured_observation_pool_is_rejected():
    observation = ObservationBatch(
        source="fixture",
        block_number=1,
        observed_at=100,
        pools={
            "pool-a": PoolObservation("pool-a", balance_raw=100),
            "pool-extra": PoolObservation("pool-extra", balance_raw=200),
        },
    )
    with pytest.raises(ValueError, match="unconfigured pools"):
        run_offline_cycle(config(), MonitorState(), observation)


def test_zero_balance_remains_a_baseline_boundary():
    state = MonitorState(last_block=1, previous_balances={"pool-a": 0})
    result = run_offline_cycle(config(), state, batch(2, 101, 1000), {"pool-a": True})
    assert result.poll_result.pools[0].status == "baseline_set"
    assert result.deliveries == ()


def test_state_pool_ids_must_match_current_configuration():
    state = MonitorState(previous_balances={"pool-retired": 5})
    with pytest.raises(ValueError, match="state contains unconfigured pools"):
        run_offline_cycle(config(), state, batch(1, 100))


def test_alert_timestamp_cannot_exceed_last_observation_timestamp():
    state = MonitorState(
        previous_balances={"pool-a": 100},
        last_successful_alert_at={"pool-a": 120},
        last_observed_at=110,
    )
    with pytest.raises(ValueError, match="alert timestamp"):
        run_offline_cycle(config(), state, batch(1, 130))


def test_observation_timestamp_cannot_move_backwards():
    state = MonitorState(
        last_block=10,
        previous_balances={"pool-a": 100},
        last_observed_at=120,
    )
    with pytest.raises(ValueError, match="must not move backwards"):
        run_offline_cycle(config(), state, batch(11, 119))


def test_equal_observation_timestamp_is_allowed_for_later_block():
    state = MonitorState(
        last_block=10,
        previous_balances={"pool-a": 100},
        last_observed_at=120,
    )
    result = run_offline_cycle(config(), state, batch(11, 120, 100))
    assert result.state_snapshot["last_observed_at"] == 120


def test_v1_restored_state_can_continue_and_is_upgraded():
    legacy_snapshot = {
        "schema_version": 1,
        "last_block": 10,
        "previous_balances": {"pool-a": 100},
        "last_successful_alert_at": {},
    }
    legacy_state = restore_state(legacy_snapshot)
    assert legacy_state.last_observed_at is None
    result = run_offline_cycle(config(), legacy_state, batch(11, 110, 100))
    assert result.state_snapshot["schema_version"] == 2
    assert result.state_snapshot["last_observed_at"] == 110


def test_restored_snapshot_continues_from_next_completed_block():
    first = run_offline_cycle(config(), MonitorState(), batch(10, 100, 100))
    recovered_state = restore_state(first.state_snapshot)

    second = run_offline_cycle(
        config(), recovered_state, batch(11, 110, 120), {"pool-a": True}
    )

    assert second.poll_result.pools[0].status == "alert_delivered"
    assert second.deliveries[0].intent.block_number == 11
    assert second.state_snapshot["last_block"] == 11
    assert second.state_snapshot["previous_balances"] == {"pool-a": 120}


def test_completed_block_cannot_be_replayed_after_snapshot_restore():
    initial = MonitorState(previous_balances={"pool-a": 100})
    completed = run_offline_cycle(
        config(), initial, batch(11, 110, 120), {"pool-a": True}
    )
    recovered_state = restore_state(completed.state_snapshot)

    with pytest.raises(ValueError, match="strictly advance"):
        run_offline_cycle(
            config(), recovered_state, batch(11, 110, 120), {"pool-a": True}
        )


def test_recovery_preserves_deterministic_alert_identity():
    initial = MonitorState(previous_balances={"pool-a": 100})
    first = run_offline_cycle(
        config(), initial, batch(11, 110, 120), {"pool-a": True}
    )
    restored_pre_cycle_state = restore_state(
        {
            "schema_version": 2,
            "last_block": None,
            "previous_balances": {"pool-a": 100},
            "last_successful_alert_at": {},
            "last_observed_at": None,
        }
    )
    replay_from_same_checkpoint = run_offline_cycle(
        config(), restored_pre_cycle_state, batch(11, 110, 120), {"pool-a": True}
    )

    assert first.deliveries[0].intent.alert_id == replay_from_same_checkpoint.deliveries[0].intent.alert_id
    assert first.deliveries[0].attempt.attempt_id == replay_from_same_checkpoint.deliveries[0].attempt.attempt_id


def test_rejected_cycle_leaves_recovery_checkpoint_unchanged():
    checkpoint = {
        "schema_version": 2,
        "last_block": 10,
        "previous_balances": {"pool-a": 100},
        "last_successful_alert_at": {},
        "last_observed_at": 100,
    }
    state = restore_state(checkpoint)

    with pytest.raises(ValueError, match="delivery outcomes must be booleans"):
        run_offline_cycle(
            config(), state, batch(11, 110, 120), {"pool-a": "not-a-boolean"}
        )

    assert state.last_block == 10
    assert state.previous_balances == {"pool-a": 100}
    assert state.last_successful_alert_at == {}
    assert state.last_observed_at == 100


def test_alert_identifiers_have_unambiguous_component_boundaries():
    first = run_offline_cycle(
        [PoolConfig("2:y", 0.10, 60)],
        MonitorState(previous_balances={"2:y": 100}),
        ObservationBatch(
            source="x",
            block_number=1,
            observed_at=10,
            pools={"2:y": PoolObservation("2:y", balance_raw=120)},
        ),
        {"2:y": True},
    )
    second = run_offline_cycle(
        [PoolConfig("y", 0.10, 60)],
        MonitorState(previous_balances={"y": 100}),
        ObservationBatch(
            source="x:1",
            block_number=2,
            observed_at=10,
            pools={"y": PoolObservation("y", balance_raw=120)},
        ),
        {"y": True},
    )

    first_id = first.deliveries[0].intent.alert_id
    second_id = second.deliveries[0].intent.alert_id
    assert first_id != second_id
    assert first_id.startswith("offline:v2:")
    assert second_id.startswith("offline:v2:")


@pytest.mark.parametrize(
    "event_summaries, message",
    [
        ([], "event_summaries must be a dictionary"),
        ({"unknown-pool": ("context",)}, "unknown pool"),
        ({"pool-a": ["context"]}, "must be a tuple"),
        ({" ": ("context",)}, "non-empty strings"),
    ],
)
def test_invalid_event_summaries_are_rejected_at_boundary(event_summaries, message):
    with pytest.raises(ValueError, match=message):
        run_offline_cycle(
            config(), MonitorState(), batch(1, 100), event_summaries=event_summaries
        )


def test_event_summaries_are_validated_even_without_an_alert():
    with pytest.raises(ValueError, match="unknown pool"):
        run_offline_cycle(
            config(),
            MonitorState(),
            batch(1, 100),
            event_summaries={"retired-pool": ("context",)},
        )
