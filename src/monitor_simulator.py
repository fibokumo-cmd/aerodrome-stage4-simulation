from dataclasses import dataclass, field


@dataclass(frozen=True)
class PoolConfig:
    name: str
    threshold_fraction: float
    cooldown_seconds: int


@dataclass
class MonitorState:
    last_block: int | None = None
    previous_balances: dict[str, int] = field(default_factory=dict)
    last_successful_alert_at: dict[str, int] = field(default_factory=dict)
    # Stage 5 orchestration metadata; the Stage 4 poll algorithm does not use it.
    last_observed_at: int | None = None


@dataclass(frozen=True)
class PoolResult:
    pool: str
    status: str
    change_fraction: float | None = None
    note: str = ""


@dataclass(frozen=True)
class PollResult:
    state: MonitorState
    pools: tuple[PoolResult, ...]


def poll(
    configs: list[PoolConfig],
    state: MonitorState,
    now: int,
    block_number: int,
    balances_raw: dict[str, int],
    delivery_results: dict[str, bool] | None = None,
    event_summaries: dict[str, tuple] | None = None,
) -> PollResult:
    """Run one deterministic, offline monitoring poll."""
    if state.last_block is not None and block_number < state.last_block:
        raise ValueError("Block number cannot move backwards")

    if len({c.name for c in configs}) != len(configs):
        raise ValueError("Pool names must be unique")

    deliveries = delivery_results or {}
    events = event_summaries or {}

    next_state = MonitorState(
        last_block=block_number,
        previous_balances=dict(state.previous_balances),
        last_successful_alert_at=dict(state.last_successful_alert_at),
    )
    results = []

    for config in configs:
        if config.name not in balances_raw:
            results.append(PoolResult(config.name, "read_failed",
                                      note="Balance unavailable; baseline retained."))
            continue

        current = balances_raw[config.name]
        if not isinstance(current, int) or current < 0:
            raise ValueError("Balances must be non-negative integers")

        previous = next_state.previous_balances.get(config.name)
        next_state.previous_balances[config.name] = current

        if previous is None or previous == 0:
            results.append(PoolResult(config.name, "baseline_set"))
            continue

        change = (current - previous) / previous
        if abs(change) < config.threshold_fraction:
            results.append(PoolResult(config.name, "below_threshold", change))
            continue

        last_alert = next_state.last_successful_alert_at.get(config.name)
        if last_alert is not None and now - last_alert < config.cooldown_seconds:
            results.append(PoolResult(config.name, "cooldown", change))
            continue

        if config.name not in deliveries:
            results.append(PoolResult(
                config.name, "delivery_suppressed", change,
                "No delivery outcome supplied; no notification was attempted."
            ))
            continue

        if not deliveries[config.name]:
            results.append(PoolResult(
                config.name, "delivery_failed", change,
                "Notification failed; cooldown not advanced. "
                "The balance baseline advanced, so unchanged balance "
                "will not automatically retry."
            ))
            continue

        next_state.last_successful_alert_at[config.name] = now
        results.append(PoolResult(
            config.name, "alert_delivered", change,
            f"Event context supplied: {len(events.get(config.name, ())) } item(s); "
            "event context does not prove causation."
        ))

    return PollResult(next_state, tuple(results))
