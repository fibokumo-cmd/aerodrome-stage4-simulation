"""Offline orchestration across observation, monitoring, alert, and state contracts.

This module is deliberately provider-free. It accepts an already-constructed
observation batch and explicit mock delivery outcomes; it performs no I/O.
"""
from __future__ import annotations

from dataclasses import dataclass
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


def run_offline_cycle(
    configs: list[PoolConfig],
    state: MonitorState,
    batch: ObservationBatch,
    delivery_outcomes: dict[str, bool] | None = None,
    event_summaries: dict[str, tuple] | None = None,
) -> OrchestrationResult:
    """Run one deterministic cycle using explicit synthetic inputs.

    Delivery outcomes are keyed by configured pool name. A missing outcome
    suppresses delivery; a supplied boolean is passed to the existing engine.
    The state snapshot is serialized and restored in memory as a validation
    boundary only. No disk, database, RPC, or notification operation occurs.
    """
    if not isinstance(configs, list) or any(
        not isinstance(config, PoolConfig) for config in configs
    ):
        raise ValueError("configs must be a list of PoolConfig values")
    if not isinstance(state, MonitorState):
        raise ValueError("state must be a MonitorState")
    if not isinstance(batch, ObservationBatch):
        raise ValueError("batch must be an ObservationBatch")

    outcomes = {} if delivery_outcomes is None else delivery_outcomes
    if not isinstance(outcomes, dict):
        raise ValueError("delivery_outcomes must be a dictionary")
    configured_names = {config.name for config in configs}
    if any(name not in configured_names for name in outcomes):
        raise ValueError("delivery outcome supplied for an unknown pool")
    if any(not isinstance(value, bool) for value in outcomes.values()):
        raise ValueError("delivery outcomes must be booleans")

    # Validate/copy the incoming state so callers' state is not mutated.
    initial_state = restore_state(serialize_state(state))
    observation = adapt_observation(
        batch, expected_pool_ids=configured_names
    )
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
        # These statuses are emitted only for a threshold-qualified decision
        # with an explicit mock outcome. The engine supplies the change value.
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
    # Confirm that the produced snapshot is restorable before returning it.
    restore_state(snapshot)

    return OrchestrationResult(
        observation=observation,
        poll_result=poll_result,
        deliveries=tuple(records),
        state_snapshot=snapshot,
    )
