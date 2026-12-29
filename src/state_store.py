"""Versioned, offline serialization for monitor state snapshots."""

from __future__ import annotations

from typing import Any

from src.monitor_simulator import MonitorState

SCHEMA_VERSION = 2
_V1_KEYS = {
    "schema_version",
    "last_block",
    "previous_balances",
    "last_successful_alert_at",
}
_V2_KEYS = _V1_KEYS | {"last_observed_at"}


def _non_negative_int(value: Any, field: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value


def _validate_mapping(value: Any, field: str) -> dict[str, int]:
    if type(value) is not dict:
        raise ValueError(f"{field} must be a dictionary")

    validated: dict[str, int] = {}
    for key, item in value.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError(f"{field} keys must be non-empty strings")
        validated[key] = _non_negative_int(item, f"{field}[{key!r}]")
    return validated


def serialize_state(state: MonitorState) -> dict[str, Any]:
    """Return a validated JSON-compatible v2 snapshot without mutating state."""
    if not isinstance(state, MonitorState):
        raise ValueError("state must be a MonitorState")

    last_block = state.last_block
    if last_block is not None:
        last_block = _non_negative_int(last_block, "last_block")

    last_observed_at = state.last_observed_at
    if last_observed_at is not None:
        last_observed_at = _non_negative_int(last_observed_at, "last_observed_at")

    return {
        "schema_version": SCHEMA_VERSION,
        "last_block": last_block,
        "previous_balances": _validate_mapping(
            state.previous_balances, "previous_balances"
        ),
        "last_successful_alert_at": _validate_mapping(
            state.last_successful_alert_at, "last_successful_alert_at"
        ),
        "last_observed_at": last_observed_at,
    }


def restore_state(snapshot: Any) -> MonitorState:
    """Restore v1 or v2 snapshots; v1 migrates with unknown observation time."""
    if type(snapshot) is not dict:
        raise ValueError("snapshot must be a dictionary")

    version = snapshot.get("schema_version")
    if type(version) is not int or version not in {1, SCHEMA_VERSION}:
        raise ValueError(f"unsupported snapshot schema version: {version!r}")

    expected_keys = _V1_KEYS if version == 1 else _V2_KEYS
    if set(snapshot) != expected_keys:
        raise ValueError("snapshot has missing or unsupported fields")

    last_block = snapshot["last_block"]
    if last_block is not None:
        last_block = _non_negative_int(last_block, "last_block")

    previous_balances = _validate_mapping(
        snapshot["previous_balances"], "previous_balances"
    )
    last_successful_alert_at = _validate_mapping(
        snapshot["last_successful_alert_at"], "last_successful_alert_at"
    )
    last_observed_at = None
    if version == 2 and snapshot["last_observed_at"] is not None:
        last_observed_at = _non_negative_int(
            snapshot["last_observed_at"], "last_observed_at"
        )

    return MonitorState(
        last_block=last_block,
        previous_balances=previous_balances,
        last_successful_alert_at=last_successful_alert_at,
        last_observed_at=last_observed_at,
    )
