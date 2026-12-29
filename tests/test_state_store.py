import copy

import pytest

from src.monitor_simulator import MonitorState
from src.state_store import SCHEMA_VERSION, restore_state, serialize_state


def test_empty_state_round_trip():
    state = MonitorState()
    assert restore_state(serialize_state(state)) == state


def test_populated_state_round_trip():
    state = MonitorState(
        last_block=123,
        previous_balances={"pool-a": 0, "pool-b": 900},
        last_successful_alert_at={"pool-b": 456},
        last_observed_at=500,
    )
    restored = restore_state(serialize_state(state))
    assert restored == state
    assert restored is not state
    assert restored.previous_balances is not state.previous_balances


def test_snapshot_has_explicit_current_schema_version():
    assert serialize_state(MonitorState())["schema_version"] == SCHEMA_VERSION == 2


def test_legacy_v1_snapshot_migrates_with_unknown_observation_time():
    legacy = {
        "schema_version": 1,
        "last_block": 12,
        "previous_balances": {"pool-a": 100},
        "last_successful_alert_at": {"pool-a": 10},
    }
    restored = restore_state(legacy)
    assert restored.last_block == 12
    assert restored.previous_balances == {"pool-a": 100}
    assert restored.last_successful_alert_at == {"pool-a": 10}
    assert restored.last_observed_at is None
    assert serialize_state(restored)["schema_version"] == 2


def test_serialize_does_not_mutate_state():
    state = MonitorState(7, {"pool-a": 8}, {"pool-a": 9}, 10)
    before = copy.deepcopy(state)
    serialize_state(state)
    assert state == before


def test_restore_does_not_reuse_snapshot_mappings():
    snapshot = serialize_state(MonitorState(1, {"pool-a": 2}, {}))
    restored = restore_state(snapshot)
    restored.previous_balances["pool-a"] = 99
    assert snapshot["previous_balances"]["pool-a"] == 2


@pytest.mark.parametrize("value", [-1, True, 1.5, "1"])
def test_rejects_invalid_last_block(value):
    with pytest.raises(ValueError):
        serialize_state(MonitorState(last_block=value))


@pytest.mark.parametrize("value", [-1, True, 1.5, "1"])
def test_rejects_invalid_observation_timestamp(value):
    with pytest.raises(ValueError):
        serialize_state(MonitorState(last_observed_at=value))


@pytest.mark.parametrize("value", [-1, True, 1.5, "1"])
def test_rejects_invalid_balance_values(value):
    with pytest.raises(ValueError):
        serialize_state(MonitorState(previous_balances={"pool-a": value}))


@pytest.mark.parametrize("value", [-1, True, 1.5, "1"])
def test_rejects_invalid_alert_timestamps(value):
    with pytest.raises(ValueError):
        serialize_state(MonitorState(last_successful_alert_at={"pool-a": value}))


def test_rejects_blank_pool_identifier():
    with pytest.raises(ValueError):
        serialize_state(MonitorState(previous_balances={" ": 1}))


def test_rejects_non_dictionary_snapshot():
    with pytest.raises(ValueError):
        restore_state([])


@pytest.mark.parametrize("version", [0, 3, True, "1", None])
def test_rejects_unsupported_schema_version(version):
    snapshot = serialize_state(MonitorState())
    snapshot["schema_version"] = version
    with pytest.raises(ValueError, match="schema version"):
        restore_state(snapshot)


def test_rejects_missing_snapshot_field():
    snapshot = serialize_state(MonitorState())
    del snapshot["previous_balances"]
    with pytest.raises(ValueError, match="fields"):
        restore_state(snapshot)


def test_rejects_unknown_snapshot_field():
    snapshot = serialize_state(MonitorState())
    snapshot["unexpected"] = "value"
    with pytest.raises(ValueError, match="fields"):
        restore_state(snapshot)


def test_rejects_corrupt_nested_value():
    snapshot = serialize_state(MonitorState())
    snapshot["previous_balances"] = {"pool-a": True}
    with pytest.raises(ValueError):
        restore_state(snapshot)


def test_rejects_non_dictionary_nested_mapping():
    snapshot = serialize_state(MonitorState())
    snapshot["previous_balances"] = []
    with pytest.raises(ValueError):
        restore_state(snapshot)


def test_rejects_invalid_v2_observation_timestamp():
    snapshot = serialize_state(MonitorState(last_observed_at=100))
    snapshot["last_observed_at"] = True
    with pytest.raises(ValueError, match="last_observed_at"):
        restore_state(snapshot)
