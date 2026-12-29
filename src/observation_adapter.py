"""Offline observation contract and adapter for Stage 5.

This module contains no network or provider integrations. It validates synthetic
observation batches and maps successful reads into the Stage 4 poll() inputs.
"""

from dataclasses import dataclass
from collections.abc import Iterable


@dataclass(frozen=True)
class PoolObservation:
    pool_id: str
    balance_raw: int | None = None
    read_error: str | None = None


@dataclass(frozen=True)
class ObservationBatch:
    source: str
    block_number: int
    observed_at: int
    pools: dict[str, PoolObservation]


@dataclass(frozen=True)
class AdaptedObservation:
    source: str
    block_number: int
    observed_at: int
    balances_raw: dict[str, int]
    read_errors: dict[str, str]


def _require_non_empty_string(value: object, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")


def _require_non_negative_integer(value: object, field_name: str) -> None:
    # bool is an int subclass in Python, but is not valid numeric input here.
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer")


def _validate_expected_pool_ids(
    expected_pool_ids: Iterable[str] | None,
) -> set[str] | None:
    if expected_pool_ids is None:
        return None
    if isinstance(expected_pool_ids, (str, bytes, bytearray)):
        raise ValueError("expected_pool_ids must be an iterable of pool ID strings")
    if not isinstance(expected_pool_ids, Iterable):
        raise ValueError("expected_pool_ids must be an iterable of pool ID strings")

    expected_items = list(expected_pool_ids)
    expected: set[str] = set()
    for pool_id in expected_items:
        _require_non_empty_string(pool_id, "expected pool id")
        if pool_id in expected:
            raise ValueError("expected_pool_ids must not contain duplicates")
        expected.add(pool_id)
    return expected


def adapt_observation(
    batch: ObservationBatch,
    expected_pool_ids: Iterable[str] | None = None,
) -> AdaptedObservation:
    """Validate a batch and separate successful balances from read failures.

    Failed and absent reads are represented in read_errors and are deliberately
    omitted from balances_raw. They are never converted to zero. If supplied,
    expected_pool_ids must be an iterable of unique, non-empty string IDs.
    """
    if not isinstance(batch, ObservationBatch):
        raise ValueError("batch must be an ObservationBatch")

    _require_non_empty_string(batch.source, "source")
    _require_non_negative_integer(batch.block_number, "block_number")
    _require_non_negative_integer(batch.observed_at, "observed_at")

    if not isinstance(batch.pools, dict):
        raise ValueError("pools must be a dictionary")

    expected = _validate_expected_pool_ids(expected_pool_ids)

    balances: dict[str, int] = {}
    errors: dict[str, str] = {}

    for key, observation in batch.pools.items():
        _require_non_empty_string(key, "pool key")
        if not isinstance(observation, PoolObservation):
            raise ValueError(f"observation for {key} must be a PoolObservation")
        _require_non_empty_string(observation.pool_id, "pool_id")
        if observation.pool_id != key:
            raise ValueError(f"pool key and pool_id must match for {key}")

        has_balance = observation.balance_raw is not None
        has_error = observation.read_error is not None
        if has_balance == has_error:
            raise ValueError(
                f"{key} must contain exactly one of balance_raw or read_error"
            )

        if has_balance:
            _require_non_negative_integer(observation.balance_raw, "balance_raw")
            balances[key] = observation.balance_raw
        else:
            _require_non_empty_string(observation.read_error, "read_error")
            errors[key] = observation.read_error.strip()

    if expected is not None:
        for pool_id in expected:
            if pool_id not in batch.pools:
                errors[pool_id] = "Observation missing from batch"

    return AdaptedObservation(
        source=batch.source,
        block_number=batch.block_number,
        observed_at=batch.observed_at,
        balances_raw=balances,
        read_errors=errors,
    )
