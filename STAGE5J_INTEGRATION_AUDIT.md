# Stage 5J — End-to-End Integration Consistency Audit

**Status:** Read-only audit complete; follow-up hardening is recommended.  
**Audit basis:** Source and test files on `main` at the Stage 5I accepted revision.  
**Runtime changes:** None.

## Scope reviewed

The audit traced the offline path across:

1. observation batch validation and normalization;
2. Stage 4 monitoring decisions;
3. alert intent, attempt, and result construction;
4. state snapshot serialization and restoration;
5. recovery and replay boundaries;
6. repository documentation and reported acceptance status.

## Confirmed consistency

- The orchestrator validates configuration, block progression, timestamps, configured pool IDs, and mock delivery outcomes before calling the monitoring engine.
- Failed and missing reads remain separate from successful balances; they are not converted to zero.
- The Stage 4 poller operates on a copied state in the orchestrated path, and the caller's state is not mutated.
- Alert records are constructed only for delivered or failed mock attempts and are checked with `validate_delivery_pair()`.
- The returned snapshot is serialized and restored for structural validation before the result is returned.
- Restored snapshots reject a block already recorded as completed; a later block can continue.
- Stage 4 polling semantics remain unchanged.
- No network, provider, wallet, database, notification, or durable-storage integration exists.

## Findings

### J-01 — Alert identifier components are delimiter-concatenated

**Severity:** Medium  
**Location:** `src/offline_orchestrator.py`, alert/attempt ID construction.

The current identifier format concatenates source, block number, and pool name using colons. Source and pool identifiers are only required to be non-empty strings; colons are not prohibited. Therefore distinct component tuples can produce the same textual identifier.

**Impact:** Deterministic identifiers are stable for a given input, but the current encoding does not guarantee collision-free component boundaries.

**Recommendation:** Use an unambiguous encoding (for example, length-prefixed components or canonical structured serialization) and add adversarial tests. This does not create provider-side idempotency.

### J-02 — Event-summary input is not validated at the orchestration boundary

**Severity:** Medium  
**Location:** `src/offline_orchestrator.py`, `event_summaries`.

The public argument is annotated as a mapping from pool IDs to tuples, but the orchestrator does not validate the mapping type, configured pool keys, or tuple values. The Stage 4 engine later calls `len()` on a supplied per-pool value when an alert is delivered. Malformed values can therefore fail late or be silently ignored for pools that do not produce alerts.

**Impact:** Input errors are not consistently rejected at the boundary, and the accepted contract is weaker than the function signature suggests.

**Recommendation:** Define and enforce the event-summary shape before monitoring begins. Keep summaries contextual only; they must not be treated as evidence of causation.

### J-03 — Optional expected-pool iterable has an underspecified input boundary

**Severity:** Low  
**Location:** `src/observation_adapter.py`, `adapt_observation()`.

When `expected_pool_ids` is supplied, it is immediately converted to a set. The function does not first reject strings, non-iterables, or malformed iterable members as a collection-level input. A string is treated as an iterable of characters, while a non-iterable raises a native `TypeError` rather than the adapter's documented `ValueError` validation style.

**Impact:** The adapter's optional public input has inconsistent error behavior.

**Recommendation:** Validate the collection shape and each identifier explicitly, then add tests for strings, non-iterables, and malformed members.

## Known intentional boundaries (not new defects)

- Direct callers of Stage 4 `poll()` do not receive all Stage 5 orchestration validation. New integrations must use `run_offline_cycle()`.
- The Stage 4 zero-balance baseline behavior remains unchanged.
- Failed deliveries do not create retries, a pending-alert queue, or an outbox.
- Snapshots are returned as values; no durable persistence or crash-proof recovery is provided.
- Deterministic IDs do not provide exactly-once delivery or external deduplication.
- No live Aerodrome contract, RPC endpoint, Telegram bot, wallet, or production environment has been verified.

## Audit conclusion

The offline pipeline is structurally connected and the accepted tests exercise its principal success, failure, state, and replay paths. Three boundary-hardening items remain: identifier encoding, event-summary validation, and expected-pool iterable validation.

Stage 5J is an audit milestone, not a production-readiness approval. Address the findings in a separate, test-driven hardening stage before considering any provider adapters.
