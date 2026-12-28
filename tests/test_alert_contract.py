import pytest

from src.alert_contract import (
    AlertIntent,
    DeliveryAttempt,
    DeliveryResult,
    validate_delivery_pair,
)


def sample_intent():
    return AlertIntent(
        alert_id="alert-001",
        pool_id="WETH/USDC",
        block_number=42,
        observed_at=100,
        change_fraction=0.06,
    )


def sample_attempt():
    return DeliveryAttempt(
        attempt_id="attempt-001",
        alert_id="alert-001",
        attempted_at=101,
    )


def test_alert_intent_is_distinct_from_delivery():
    intent = sample_intent()

    assert intent.alert_id == "alert-001"
    assert intent.pool_id == "WETH/USDC"
    assert intent.change_fraction == 0.06


def test_valid_successful_mock_delivery_pair():
    intent = sample_intent()
    attempt = sample_attempt()
    result = DeliveryResult("attempt-001", True, 102)

    validate_delivery_pair(intent, attempt, result)


def test_valid_failed_mock_delivery_pair():
    intent = sample_intent()
    attempt = sample_attempt()
    result = DeliveryResult(
        "attempt-001", False, 102, reason="synthetic provider unavailable"
    )

    validate_delivery_pair(intent, attempt, result)


def test_rejects_attempt_for_different_alert():
    intent = sample_intent()
    attempt = DeliveryAttempt("attempt-001", "alert-other", 101)
    result = DeliveryResult("attempt-001", True, 102)

    with pytest.raises(ValueError, match="alert_id"):
        validate_delivery_pair(intent, attempt, result)


def test_rejects_result_for_different_attempt():
    with pytest.raises(ValueError, match="attempt_id"):
        validate_delivery_pair(
            sample_intent(),
            sample_attempt(),
            DeliveryResult("attempt-other", True, 102),
        )


def test_rejects_attempt_before_observation():
    with pytest.raises(ValueError, match="cannot precede"):
        validate_delivery_pair(
            sample_intent(),
            DeliveryAttempt("attempt-001", "alert-001", 99),
            DeliveryResult("attempt-001", True, 102),
        )


def test_rejects_result_before_attempt():
    with pytest.raises(ValueError, match="cannot precede"):
        validate_delivery_pair(
            sample_intent(),
            sample_attempt(),
            DeliveryResult("attempt-001", True, 100),
        )


@pytest.mark.parametrize("value", [-1, True, 1.5, "42"])
def test_intent_rejects_invalid_block_number(value):
    with pytest.raises(ValueError):
        AlertIntent("a", "pool", value, 100, 0.05)


@pytest.mark.parametrize("value", [-1, True, 1.5, "100"])
def test_intent_rejects_invalid_observation_time(value):
    with pytest.raises(ValueError):
        AlertIntent("a", "pool", 1, value, 0.05)


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), float("-inf"), "0.1"])
def test_intent_rejects_invalid_change_fraction(value):
    with pytest.raises(ValueError):
        AlertIntent("a", "pool", 1, 100, value)


def test_failed_result_requires_reason():
    with pytest.raises(ValueError, match="reason"):
        DeliveryResult("attempt-001", False, 102)


def test_successful_result_rejects_failure_reason():
    with pytest.raises(ValueError, match="must not include"):
        DeliveryResult("attempt-001", True, 102, reason="not actually successful")


def test_result_requires_boolean_success_flag():
    with pytest.raises(ValueError, match="boolean"):
        DeliveryResult("attempt-001", "yes", 102)


def test_attempt_and_result_ids_must_be_non_empty():
    with pytest.raises(ValueError):
        DeliveryAttempt("", "alert-001", 101)
    with pytest.raises(ValueError):
        DeliveryResult("", True, 102)
