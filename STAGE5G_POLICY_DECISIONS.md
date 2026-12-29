# Stage 5G — Policy Decisions and Validation

**Status:** Implemented in the offline orchestrator  
**Scope:** Explicit policy choices and stricter Stage 5 orchestration validation  
**Stage 4 engine:** Unchanged

## Decisions

1. **Duplicate/stale blocks:** Reject a batch when its block number is less than or equal to the saved last block. Stage 5 cycles therefore require strictly increasing block numbers. This avoids replaying the same source/block/pool alert identity through the orchestrator.
2. **Zero-balance semantics:** Retain the existing Stage 4 behavior: a previous balance of zero causes the next successful observation to establish a new baseline. A zero-to-positive transition does not generate a relative-change alert because the denominator is zero. This conservative behavior is now explicitly tested; reconsider it only with a product-level alert policy.
3. **Threshold configuration:** Require a non-empty pool name and a finite, positive numeric threshold. Zero, negative, boolean, string, NaN, and infinite thresholds are rejected. No arbitrary upper bound is imposed.
4. **Cooldown configuration:** Require a non-negative integer number of seconds; booleans are rejected.
5. **Observation time:** Interpret `observed_at` as a non-negative Unix timestamp in seconds. The orchestrator rejects booleans, floats, and negative values. Cross-cycle timestamp monotonicity is not enforced yet because the current state schema does not persist the last observation timestamp.
6. **Unexpected pools:** Reject observations for pool IDs not present in the active configuration. Missing configured pools remain explicit read errors.
7. **Delivery failure:** Keep the current no-automatic-retry policy. A failed attempt is recorded, cooldown is not advanced, and an unchanged balance does not recreate the alert. Durable retry/outbox semantics are deferred until explicitly designed.
8. **State compatibility:** Snapshot structural validation remains in place. Configuration-aware state migration and compatibility checks are deferred.

## Implementation

- Added orchestrator-level validation for configuration names, thresholds, cooldowns, block numbers, timestamps, and unexpected pool IDs.
- Added strict block advancement at the orchestration boundary.
- Kept Stage 4 `poll()` source and semantics unchanged.
- Added tests for duplicate/stale blocks, invalid configuration values, invalid block/time values, unexpected pool IDs, and zero-balance behavior.

## Remaining limitations

- Direct callers of the Stage 4 `poll()` function do not receive all new Stage 5 validation. New integrations must enter through `run_offline_cycle()`.
- The state schema does not yet retain last observation time, so timestamp regression across cycles cannot be detected.
- Zero-to-positive transitions remain baseline-only.
- Failed delivery has no durable retry or idempotent outbox.
- This is still an offline simulator. No live data, notifications, storage, wallet, or production resource is connected.

## Acceptance

Run the full offline test suite and Python compilation checks. The Stage 5G changes are accepted only if all tests pass and Stage 4 behavior remains unchanged.
