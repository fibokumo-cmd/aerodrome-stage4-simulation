# Stage 5A — Integration Contract

**Status:** Proposed interface contract  
**Scope:** Offline design and mock-driven verification only  
**Depends on:** Stage 4 reconstructed offline simulator

## 1. Purpose

This document defines the boundaries between the monitoring engine and future observation, alert-delivery, and state-storage adapters.

Stage 4 remains unchanged. This contract does not add live RPC access, Telegram or other notification delivery, a database, wallet functionality, or production deployment. The existing Stage 4 package is a reconstruction, not the original upstream package.

## 2. Design principles

1. **Keep observation separate from decisions.** An observation adapter reads and normalizes source data; it does not decide whether an alert should fire.
2. **Preserve raw units.** Balances remain non-negative integers in their source's smallest units. Do not convert balances to floating-point values in the adapter.
3. **Make partial failures explicit.** A failed pool read must not be represented as a zero balance.
4. **Keep the engine deterministic.** Given the same input, state, time, and simulated delivery outcomes, the engine should produce the same result.
5. **Separate alert intent from delivery.** A monitoring decision and a successful notification are different events.
6. **Keep persistence outside the engine.** The engine should receive state and return updated state; a future storage adapter can save and restore snapshots.
7. **Treat event summaries as context only.** They do not establish that an event caused a balance change.

## 3. Component boundaries

| Component | Responsibility | Stage 5A status |
|---|---|---|
| Observation adapter | Read source data and normalize it into the observation contract | Interface only; mock data |
| Monitoring engine | Apply threshold, baseline, and cooldown rules | Existing Stage 4 `poll()` |
| Alert adapter | Represent a delivery attempt and its outcome | Mock outcomes only |
| State store | Save and restore versioned monitor state | Interface only; no database |

No component in Stage 5A should make network calls or access live infrastructure.

## 4. Observation contract

A future adapter should produce an observation batch with:

- `source`: stable identifier for the observation source.
- `block_number`: non-negative integer identifying the observed block.
- `observed_at`: observation timestamp, with its unit and time standard documented by the adapter.
- `pools`: mapping of pool identifiers to either a successful raw balance or a read error.

Conceptual Python shape:

```python
@dataclass(frozen=True)
class PoolObservation:
    pool_id: str
    balance_raw: int | None
    read_error: str | None


@dataclass(frozen=True)
class ObservationBatch:
    source: str
    block_number: int
    observed_at: int
    pools: dict[str, PoolObservation]
```

For each pool, exactly one of `balance_raw` or `read_error` should be present. A successful balance must be a non-negative integer; booleans must be rejected explicitly even though Python treats `bool` as a subclass of `int`.

### Mapping into Stage 4

The current Stage 4 engine accepts a mapping of pool names to integer balances. A missing key represents a failed or unavailable read. Therefore, the adapter mapping should:

- include only successful reads in `balances_raw`;
- omit failed reads rather than substituting zero;
- retain sanitized error information separately for diagnostics;
- pass the batch block number to the engine;
- use a clearly defined timestamp value for the engine's `now` input.

The adapter must not silently change token decimals or raw units. Pool identifiers must map consistently to the names configured in the monitor.

## 5. Monitoring-engine behavior to preserve

The current reconstructed Stage 4 implementation has these behaviors:

- A lower block number than the previous state is rejected. An equal block number is currently accepted.
- The first valid observation establishes a baseline.
- A missing balance produces a read-failed result and retains the previous baseline for that pool.
- A valid balance becomes the new baseline before threshold and delivery handling.
- A relative change whose absolute value is below the configured threshold is below threshold. Equality with the threshold is therefore eligible to alert.
- A cooldown blocks delivery while elapsed time is less than the configured cooldown. Equality with the cooldown duration permits another attempt.
- A suppressed or failed delivery does not advance the last-successful-alert timestamp.
- Because the baseline has already advanced, an unchanged subsequent balance does not automatically retry a previously failed alert.
- Event summaries are contextual only; they do not prove causation.

These are descriptions of current reconstructed behavior, not endorsements of every policy. Any behavior change must be deliberate, documented, and covered by tests.

## 6. Alert-delivery contract

The current `delivery_results` input is a boolean test seam. It is not a real sender and should remain mock-driven in Stage 5A.

A future alert boundary should distinguish:

- **Alert intent:** the engine determined that a pool met the alert conditions.
- **Delivery attempt:** an adapter attempted to deliver that intent.
- **Delivery result:** success or failure, with a sanitized reason and an attempt identifier where available.

Do not treat a successful monitoring decision as proof that a notification was delivered. Do not add automatic retries until retry policy, duplicate handling, and idempotency are explicitly designed and tested.

## 7. State-storage contract

The current `MonitorState` is in-memory. Restart recovery is not implemented.

A future storage adapter should support:

- saving a complete state snapshot;
- restoring a snapshot with an explicit schema version;
- validating restored values before use;
- avoiding partially written snapshots;
- rejecting unsupported schema versions rather than guessing how to interpret them.

Stage 5A does not select or provision a database. Mock serialization and restoration tests may be added later without introducing a live store.

## 8. Known gaps and decisions required

These issues should be resolved before implementing external adapters:

1. **Zero-balance semantics:** the current engine treats a previous balance of zero as a baseline condition again. A zero-to-positive transition therefore does not use the normal relative-change calculation.
2. **Configuration validation:** threshold fractions and cooldown values are not comprehensively validated.
3. **Integer validation:** Python booleans can currently pass checks that use `isinstance(value, int)`.
4. **Time validation:** timestamp type, monotonicity, and future/stale observation handling are not defined.
5. **Duplicate observations:** the policy for repeated block numbers and repeated observations needs to be explicit.
6. **Delivery retry policy:** current behavior does not automatically retry when the balance remains unchanged after a failed delivery.
7. **Persistence recovery:** snapshot versioning, corruption handling, and recovery behavior remain to be specified.

Do not silently resolve these gaps inside an adapter. Record the selected policy and add tests first.

## 9. Stage 5A acceptance criteria

The contract is ready to guide implementation when:

- observation mapping is covered by offline tests;
- successful reads and per-pool read failures are distinguishable;
- missing reads never become zero balances;
- raw integer units are preserved;
- block regression and threshold/cooldown boundary behavior are tested;
- delivery failure behavior is explicitly tested and documented;
- event summaries remain non-causal context;
- no live RPC, notification, database, wallet, or production dependency is introduced;
- Stage 4 source and its existing tests remain unchanged during contract drafting.

## 10. Next implementation sequence

1. Add mock observation types and adapter-mapping tests in a separate Stage 5 module.
2. Decide and test zero-balance and input-validation policies before changing engine behavior.
3. Define alert-intent and mock-delivery result types without connecting a real notification provider.
4. Define versioned state serialization and round-trip tests using local in-memory or fixture data.
5. Review the complete offline test suite before considering any external adapter.

**Safety boundary:** Until these contracts and tests are reviewed, all inputs and delivery outcomes remain synthetic. No credentials, private keys, live endpoints, or production resources are required.
