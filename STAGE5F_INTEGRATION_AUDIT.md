# Stage 5F — Integration Audit

**Status:** Static integration review completed; policy decisions and additional tests required  
**Scope:** Offline source and test review of Stage 4 reconstruction and Stage 5A–5E  
**Reviewed branch:** `main`  
**Safety boundary:** No live RPC, notification provider, database, wallet, signing, or production operation was performed.

## 1. Executive assessment

The component boundaries are coherent: observations are normalized separately, the Stage 4 engine makes monitoring decisions, delivery records are modeled independently, state snapshots are versioned, and the orchestrator composes these pieces without mutating the caller's state.

The implementation is suitable for continued offline development. It is **not yet ready for live adapters**. Several known policy gaps remain, and the audit identified additional validation and consistency cases that are not covered by the current tests.

No runtime semantics were changed as part of this audit.

## 2. Findings

### F-01 — Zero-balance transitions do not use normal change detection
**Priority:** High  
**Location:** `src/monitor_simulator.py`, `poll()`

When the previous balance is zero, the engine treats the current observation as a baseline rather than calculating a relative change. A zero-to-positive transition therefore does not trigger the normal threshold logic.

**Impact:** A potentially material transition can be silently absorbed as a new baseline.

**Required decision:** Define zero-balance semantics explicitly. Options include treating zero-to-positive as a special transition eligible for alerting, or retaining baseline-only behavior with an explicit documented rationale. Do not choose implicitly in an adapter.

**Required tests:** zero-to-zero, zero-to-positive, positive-to-zero, and positive-to-positive boundary cases.

### F-02 — Equal block numbers are accepted and can produce duplicate alert identities
**Priority:** High  
**Location:** `src/monitor_simulator.py`, `poll()`; `src/offline_orchestrator.py`, alert ID construction

The engine rejects block regression but accepts a block number equal to the previous block. The orchestrator derives alert IDs from source, block number, and pool. Reprocessing the same source/block/pool can therefore produce the same alert ID again, even if the supplied balance or mock delivery outcome differs.

**Impact:** A future delivery adapter could receive duplicate logical alert identities. Repeated observations may also advance baselines or produce repeated decisions for one block.

**Required decision:** Define whether repeated blocks are rejected, treated as idempotent replays, or accepted only when the observation payload is identical. Define how a reorg or source-specific block identity is represented before live chain reads.

**Required tests:** identical replay, same block with changed balance, repeated failed outcome, and repeated successful outcome.

### F-03 — Monitoring configuration is not validated at its boundary
**Priority:** High  
**Location:** `src/monitor_simulator.py`, `PoolConfig` and `poll()`

The engine checks duplicate pool names but does not comprehensively validate names, threshold fractions, or cooldown values. For example, a negative threshold can make any nonzero change eligible; a NaN threshold can bypass the below-threshold comparison; a negative cooldown can effectively disable cooldown enforcement.

**Impact:** Invalid configuration can produce misleading alert behavior without a clear configuration error.

**Required decision:** Specify accepted threshold range and numeric type, whether zero threshold is allowed, and whether cooldown must be a non-negative integer. Require non-empty string pool identifiers.

**Required tests:** negative, zero, NaN, infinity, boolean, string, and out-of-range thresholds; negative, boolean, and non-integer cooldowns; blank and duplicate names.

### F-04 — The public Stage 4 engine has weaker primitive validation than the Stage 5 adapters
**Priority:** High  
**Location:** `src/monitor_simulator.py`, `poll()`

The observation adapter rejects booleans for block numbers, timestamps, and balances. The engine itself uses checks such as `isinstance(current, int)`, under which Python booleans are accepted. The engine also does not independently validate `now` and `block_number` as non-negative integers.

**Impact:** Direct callers can bypass the stricter Stage 5 adapter contract and supply values that do not represent valid block, time, or balance data.

**Required decision:** Establish one canonical validation boundary. Prefer strict engine validation as defense in depth while preserving the adapter's earlier checks.

**Required tests:** direct `poll()` calls with booleans, negative values, floats, and strings for block, time, and balance inputs.

### F-05 — Timestamp units and monotonicity are not enforced end-to-end
**Priority:** High  
**Location:** `src/observation_adapter.py`; `src/monitor_simulator.py`; `src/offline_orchestrator.py`

The observation contract carries an integer `observed_at`, while the engine interprets `now` against `cooldown_seconds`. The contract documentation says the adapter must document the timestamp unit and time standard, but the data structure itself does not encode or validate them. The engine also accepts time moving backwards.

**Impact:** Milliseconds passed where seconds are expected can distort cooldown behavior by orders of magnitude. A stale or regressing timestamp can produce incorrect cooldown decisions.

**Required decision:** Fix a canonical unit and time standard (for example, Unix seconds in UTC), then define handling for stale, future, or regressing observations.

**Required tests:** unit-contract fixtures, timestamp regression, equal timestamps, and future/stale timestamp policy.

### F-06 — Failed delivery does not create a retryable pending alert
**Priority:** High  
**Location:** `src/monitor_simulator.py`, baseline update before delivery handling; `src/offline_orchestrator.py`

The engine advances the balance baseline before processing delivery. If delivery fails, the last-successful-alert timestamp is not advanced, but an unchanged next observation will not recreate the same threshold crossing. The current design documents this behavior and intentionally has no automatic retry.

**Impact:** A transient delivery failure can leave an alert undelivered unless a later balance change creates another qualifying transition.

**Required decision:** Before any real sender is added, select a retry model: durable pending alert/outbox, bounded retry with backoff, or explicitly no retry. Include idempotency and duplicate-delivery handling. Do not add retries as an incidental adapter behavior.

**Required tests:** failed attempt followed by unchanged observation, changed observation, retry success, repeated failure, and cooldown interaction.

### F-07 — Unexpected observation pools are silently ignored by the engine
**Priority:** Medium  
**Location:** `src/observation_adapter.py`, `adapt_observation()`; `src/offline_orchestrator.py`

The adapter adds errors for configured pools missing from a batch, but it does not reject observations for pool IDs that are not configured. The engine iterates configured pools only, so extra observations are silently unused.

**Impact:** A source/configuration mismatch may go unnoticed, making it harder to detect incorrect pool mappings.

**Required decision:** Choose strict rejection or explicit reporting of unexpected pool IDs. Preserve support for partial configured-pool failures.

**Required tests:** extra pool, missing pool, and mixed expected/unexpected pool batches.

### F-08 — State snapshots validate shape but not all cross-field invariants
**Priority:** Medium  
**Location:** `src/state_store.py`, `serialize_state()` and `restore_state()`

The state store validates schema version, mapping types, identifiers, and non-negative integer values. It does not validate semantic relationships such as whether alert timestamps are compatible with the last observed time, or whether stored pool keys correspond to current monitor configuration.

**Impact:** A structurally valid snapshot may still be stale or inconsistent with the active configuration and affect cooldown decisions.

**Required decision:** Define which invariants belong in generic snapshot validation and which require configuration-aware validation at orchestration startup. Consider an explicit state/config compatibility check.

**Required tests:** future alert timestamps, unknown state pool IDs, missing configured pool state, and valid migration/recovery fixtures.

## 3. Additional observations

- `adapt_observation()` accepts a general iterable for expected pool IDs; its public contract should clarify whether strings, duplicate identifiers, and malformed iterables are rejected.
- `event_summaries` is passed through without a defined validation contract. Keep it strictly contextual and bounded before accepting external data.
- Frozen dataclasses containing dictionaries are only shallowly immutable. Callers can mutate nested mappings after construction; defensive copies or immutable mapping contracts should be considered at provider boundaries.
- `validate_delivery_pair()` verifies identifier matching and event chronology, but it does not provide persistence, idempotency, retry scheduling, or proof of external delivery. Its current scope is appropriate for an offline contract.
- The state store is an in-memory serializer/validator, not durable persistence. A successful round trip does not establish crash-safe storage or recovery from partial writes.
- The Stage 4 simulator is a reconstruction. This audit does not establish equivalence to any original upstream implementation or verify live Aerodrome behavior.

## 4. Recommended remediation order

1. Decide duplicate-block/replay policy and zero-balance semantics.
2. Define configuration and timestamp contracts.
3. Add strict engine-level primitive validation.
4. Decide failed-delivery retry and idempotency policy.
5. Define handling for unexpected observation pools and state/config compatibility.
6. Add integration tests spanning the selected policies.
7. Re-run the complete offline suite and review the final contracts before considering any external adapter.

## 5. Verification status

The repository's latest user-reported local verification before this audit was **85 tests passed**, with Python compilation successful. This audit reviewed the current GitHub source and tests statically; it did not independently execute the test suite.

No production readiness claim is made. No live integration should be started until the High-priority findings have explicit decisions, implementation changes, and regression tests.

## 6. Audit conclusion

**Stage 5F static review: complete. Live-adapter readiness: not approved.**

The architecture is a sound offline foundation, but correctness at the boundaries still depends on unresolved policies around zero balances, repeated blocks, configuration, time, and failed delivery. Resolve those deliberately before introducing real data sources or notification providers.
