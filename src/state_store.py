"""Versioned, offline serialization for monitor state snapshots."""

from __future__ import annotations

from typing import Any

from src.monitor_simulator import MonitorState

SCHEMA_VERSION = 1
_REQUIRED_KEYS = {
    "schema_version",
    "last_block",
    "previous_balances",
    "last_successful_alert_at",
}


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
    """Return a validated JSON-compatible snapshot without mutating state."""
    if not isinstance(state, MonitorState):
        raise ValueError("state must be a MonitorState")

    last_block = state.last_block
    if last_block is not None:
        last_block = _non_negative_int(last_block, "last_block")

    return {
        "schema_version": SCHEMA_VERSION,
        "last_block": last_block,
        "previous_balances": _validate_mapping(
            state.previous_balances, "previous_balances"
        ),
        "last_successful_alert_at": _validate_mapping(
            state.last_successful_alert_at, "last_successful_alert_at"
        ),
    }


def restore_state(snapshot: Any) -> MonitorState:
    """Restore a complete supported snapshot; reject unknown or malformed data."""
    if type(snapshot) is not dict:
        raise ValueError("snapshot must be a dictionary")

    if set(snapshot) != _REQUIRED_KEYS:
        raise ValueError("snapshot has missing or unsupported fields")

    version = snapshot["schema_version"]
    if type(version) is not int or version != SCHEMA_VERSION:
        raise ValueError(f"unsupported snapshot schema version: {version!r}")

    last_block = snapshot["last_block"]
    if last_block is not None:
        last_block = _non_negative_int(last_block, "last_block")

    previous_balances = _validate_mapping(
        snapshot["previous_balances"], "previous_balances"
    )
    last_successful_alert_at = _validate_mapping(
        snapshot["last_successful_alert_at"], "last_successful_alert_at"
    )

    return MonitorState(
        last_block=last_block,
        previous_balances=previous_balances,
        last_successful_alert_at=last_successful_alert_at,
    )
