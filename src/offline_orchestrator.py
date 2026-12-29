"""Offline orchestration across observation, monitoring, alert, and state contracts.

This module is deliberately provider-free. It accepts an already-constructed
observation batch and explicit mock delivery outcomes; it performs no I/O.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

from src.alert_contract import (
    AlertIntent,
    DeliveryAttempt,
    DeliveryResult,
    validate_delivery_pair,
)
from src.monitor_simulator import MonitorState, PoolConfig, PollResult, poll
from src.observation_adapter import (
    AdaptedObservation,
    ObservationBatch,
    adapt_observation,
)
from src.state_store import restore_state, serialize_state


@dataclass(frozen=True)
class DeliveryRecord:
    intent: AlertIntent
    attempt: DeliveryAttempt
    result: DeliveryResult


@dataclass(frozen=True)
class OrchestrationResult:
    observation: AdaptedObservation
    poll_result: PollResult
    deliveries: tuple[DeliveryRecord, ...]
    state_snapshot: dict[str, Any]


def _validate_configs(configs: list[PoolConfig]) -> set[str]:
    if not isinstance(configs, list) or any(
        not isinstance(config, PoolConfig) for config in configs
    ):
        raise ValueError("configs must be a list of PoolConfig values")

    names: set[str] = set()
    for config in configs:
        if not isinstance(config.name, str) or not config.name.strip():
            raise ValueError("pool names must be non-empty strings")
        if config.name in names:
            raise ValueError("pool names must be unique")
        names.add(config.name)

        threshold = config.threshold_fraction
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
            raise ValueError("threshold_fraction must be a finite positive number")
        if not math.isfinite(threshold) or threshold <= 0:
            raise ValueError("threshold_fraction must be a finite positive number")

        cooldown = config.cooldown_seconds
        if type(cooldown) is not int or cooldown < 0:
            raise ValueError("cooldown_seconds must be a non-negative integer")
    return names


def run_offline_cycle(
    configs: list[PoolConfig],
    state: MonitorState,
    batch: ObservationBatch,
    delivery_outcomes: dict[str, bool] | None = None,
    event_summaries: dict[str, tuple] | None = None,
) -> OrchestrationResult:
    """Run one deterministic cycle using explicit synthetic inputs.

    Observation timestamps are Unix seconds. Blocks must strictly advance
    between cycles; replaying the same block is rejected. A missing delivery
    outcome suppresses delivery; explicit booleans are mock outcomes only.
    The caller's state is copied and never mutated. No I/O occurs.
    """
    configured_names = _validate_configs(configs)
    if not isinstance(state, MonitorState):
        raise ValueError("state must be a MonitorState")
    if not isinstance(batch, ObservationBatch):
        raise ValueError("batch must be an ObservationBatch")

    outcomes = {} if delivery_outcomes is None else delivery_outcomes
    if not isinstance(outcomes, dict):
        raise ValueError("delivery_outcomes must be a dictionary")
    if any(name not in configured_names for name in outcomes):
        raise ValueError("delivery outcome supplied for an unknown pool")
    if any(not isinstance(value, bool) for value in outcomes.values()):
        raise ValueError("delivery outcomes must be booleans")

    # Validate/copy the incoming state so callers' state is not mutated.
    initial_state = restore_state(serialize_state(state))
    if type(batch.block_number) is not int or batch.block_number < 0:
        raise ValueError("block_number must be a non-negative integer")
    if initial_state.last_block is not None and batch.block_number <= initial_state.last_block:
        raise ValueError("block number must strictly advance; duplicate or stale block")
    if type(batch.observed_at) is not int or batch.observed_at < 0:
        raise ValueError("observed_at must be a non-negative Unix timestamp in seconds")

    if not isinstance(batch.pools, dict):
        raise ValueError("pools must be a dictionary")
    unexpected = set(batch.pools) - configured_names
    if unexpected:
        raise ValueError(f"observation contains unconfigured pools: {sorted(unexpected)!r}")

    observation = adapt_observation(batch, expected_pool_ids=configured_names)
    poll_result = poll(
        configs=configs,
        state=initial_state,
        now=observation.observed_at,
        block_number=observation.block_number,
        balances_raw=observation.balances_raw,
        delivery_results=outcomes,
        event_summaries=event_summaries,
    )

    records: list[DeliveryRecord] = []
    for pool_result in poll_result.pools:
        if pool_result.status not in {"alert_delivered", "delivery_failed"}:
            continue
        if pool_result.change_fraction is None:
            raise ValueError("alert result is missing its change fraction")

        alert_id = (
            f"offline:{observation.source}:"
            f"{observation.block_number}:{pool_result.pool}"
        )
        attempt_id = f"{alert_id}:attempt-1"
        intent = AlertIntent(
            alert_id=alert_id,
            pool_id=pool_result.pool,
            block_number=observation.block_number,
            observed_at=observation.observed_at,
            change_fraction=pool_result.change_fraction,
        )
        attempt = DeliveryAttempt(
            attempt_id=attempt_id,
            alert_id=alert_id,
            attempted_at=observation.observed_at,
        )
        succeeded = pool_result.status == "alert_delivered"
        result = DeliveryResult(
            attempt_id=attempt_id,
            succeeded=succeeded,
            completed_at=observation.observed_at,
            reason=None if succeeded else "Synthetic delivery failure",
        )
        validate_delivery_pair(intent, attempt, result)
        records.append(DeliveryRecord(intent, attempt, result))

    snapshot = serialize_state(poll_result.state)
    restore_state(snapshot)

    return OrchestrationResult(
        observation=observation,
        poll_result=poll_result,
        deliveries=tuple(records),
        state_snapshot=snapshot,
    )
