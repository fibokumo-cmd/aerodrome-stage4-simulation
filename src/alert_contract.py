"""Offline alert-intent and mock-delivery contract for Stage 5.

This module records data structures and validates relationships only. It does
not send notifications, schedule retries, or perform network operations.
"""

from dataclasses import dataclass
import math


def _non_empty(value: object, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")


def _non_negative_int(value: object, field_name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer")


@dataclass(frozen=True)
class AlertIntent:
    """A monitoring decision that an alert should be considered."""

    alert_id: str
    pool_id: str
    block_number: int
    observed_at: int
    change_fraction: float

    def __post_init__(self) -> None:
        _non_empty(self.alert_id, "alert_id")
        _non_empty(self.pool_id, "pool_id")
        _non_negative_int(self.block_number, "block_number")
        _non_negative_int(self.observed_at, "observed_at")
        if isinstance(self.change_fraction, bool) or not isinstance(
            self.change_fraction, (int, float)
        ):
            raise ValueError("change_fraction must be a finite number")
        if not math.isfinite(self.change_fraction):
            raise ValueError("change_fraction must be a finite number")


@dataclass(frozen=True)
class DeliveryAttempt:
    """A record that a mock delivery attempt was initiated."""

    attempt_id: str
    alert_id: str
    attempted_at: int

    def __post_init__(self) -> None:
        _non_empty(self.attempt_id, "attempt_id")
        _non_empty(self.alert_id, "alert_id")
        _non_negative_int(self.attempted_at, "attempted_at")


@dataclass(frozen=True)
class DeliveryResult:
    """The synthetic outcome recorded for a delivery attempt."""

    attempt_id: str
    succeeded: bool
    completed_at: int
    reason: str | None = None

    def __post_init__(self) -> None:
        _non_empty(self.attempt_id, "attempt_id")
        if not isinstance(self.succeeded, bool):
            raise ValueError("succeeded must be a boolean")
        _non_negative_int(self.completed_at, "completed_at")
        if self.reason is not None:
            _non_empty(self.reason, "reason")
        if self.succeeded and self.reason is not None:
            raise ValueError("successful delivery must not include a failure reason")
        if not self.succeeded and self.reason is None:
            raise ValueError("failed delivery must include a reason")


def validate_delivery_pair(
    intent: AlertIntent,
    attempt: DeliveryAttempt,
    result: DeliveryResult,
) -> None:
    """Validate that a mock attempt and result refer to the supplied intent."""
    if not isinstance(intent, AlertIntent):
        raise ValueError("intent must be an AlertIntent")
    if not isinstance(attempt, DeliveryAttempt):
        raise ValueError("attempt must be a DeliveryAttempt")
    if not isinstance(result, DeliveryResult):
        raise ValueError("result must be a DeliveryResult")
    if attempt.alert_id != intent.alert_id:
        raise ValueError("attempt alert_id does not match alert intent")
    if result.attempt_id != attempt.attempt_id:
        raise ValueError("delivery result attempt_id does not match attempt")
    if attempt.attempted_at < intent.observed_at:
        raise ValueError("delivery attempt cannot precede the observation")
    if result.completed_at < attempt.attempted_at:
        raise ValueError("delivery result cannot precede the attempt")
