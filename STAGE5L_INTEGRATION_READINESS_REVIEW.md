# Stage 5L — Integration Readiness Review

**Status:** Read-only review complete; external integration is not approved.  
**Reviewed ref:** `main` at the review start (latest known Stage 5K documentation revision).  
**Scope:** Architecture, source contracts, tests, and project documentation.  
**Runtime changes:** None.  
**External operations:** None. No RPC calls, notifications, credentials, wallets, databases, hosted services, or production resources were accessed.

## 1. Executive assessment

The repository is a useful, deterministic offline simulation with separated observation, monitoring, alert-contract, state-serialization, and orchestration responsibilities. The Stage 5G–5K work establishes meaningful validation boundaries, explicit mock outcomes, versioned snapshots, recovery/replay tests, and collision-resistant local alert identifiers.

**Current classification: offline prototype / integration-design foundation. Not live-integration-ready and not production-ready.**

The main remaining gap is not another small validation patch. It is the absence of the operational guarantees that a real monitoring service needs:

- no chain-aware, provenance-bearing observation contract;
- no demonstrated block-hash consistency, finality, or reorganization policy;
- no durable, atomic state or alert-outbox storage;
- no delivery retry, provider idempotency, or duplicate reconciliation;
- no operational controls, telemetry, provider failure handling, or integration test evidence.

The Stage 4 monitor remains a reconstruction. Passing local simulator tests does not establish equivalence with an upstream implementation or correctness against live Aerodrome contracts.

## 2. What is established

The reviewed implementation supports these conclusions:

1. **Deterministic monitoring core:** `poll()` applies the documented baseline, threshold, cooldown, and delivery-outcome rules to supplied values.
2. **Explicit read failures:** the observation adapter keeps failed reads separate from successful raw balances; missing configured pools become read errors rather than zero.
3. **Orchestration validation:** `run_offline_cycle()` validates configuration, mock delivery outcomes, configured pool IDs, block progression, and timestamp progression before polling.
4. **Caller-state isolation:** the orchestrator validates/copies incoming state and returns a new snapshot rather than mutating the caller's state.
5. **State schema evolution:** schema v2 includes `last_observed_at`; v1 snapshots are migrated with an unknown observation timestamp.
6. **Alert record consistency:** intent, attempt, and result records are checked for matching IDs and chronological order.
7. **Replay boundaries:** offline tests cover continuation from a restored snapshot and rejection of an already-recorded block.
8. **Boundary hardening:** Stage 5K uses canonical structured alert-ID components and validates event-summary and expected-pool collection shapes.

These are offline software-contract properties. They do not demonstrate external data correctness, durable recovery, exactly-once processing, or notification delivery.

## 3. Readiness gaps and required gates

### Gate 1 — Define chain and pool identity

**Priority: Blocker**

Current pool identity is a configured string. The observation batch has a `source`, block number, timestamp, and pool mapping, but it does not formally identify:

- chain ID and network/environment;
- canonical RPC/provider identity and endpoint provenance;
- pool contract address and protocol/factory identity;
- token0/token1 contract addresses and token decimals;
- the exact balance metric being monitored (for example, reserve, liquidity position, or another contract-specific value);
- configuration version or observation schema version.

A name such as `pool-a` is not sufficient identity for cross-network monitoring. A future contract should use explicit, validated identifiers and preserve raw integer units together with token metadata. Decimal conversion should be a presentation concern, not an implicit adapter transformation.

**Required before adapter implementation:** publish a provider-neutral identity schema and an authoritative, reviewed pool/token configuration source. Validate address format and chain association. Do not infer token decimals or pool identity from display names.

### Gate 2 — Establish canonical block consistency and reorganization policy

**Priority: Blocker**

The current batch records a block number only. It cannot prove which block hash supplied the values, whether all pool reads came from the same canonical block, or whether that block was later reorganized.

Strictly increasing block numbers prevent local duplicate/stale cycles but do not solve chain reorganizations. A live adapter must define:

- block number plus block hash;
- a single pinned block reference for every pool read in a batch;
- behavior when a provider cannot serve that exact block;
- confirmation/finality policy appropriate to the selected network;
- detection and handling of a previously accepted block becoming non-canonical;
- rollback/reconciliation of state and any alerts derived from orphaned observations.

**Required before adapter implementation:** write a chain-read consistency and reorg design. Add deterministic fixtures for same-block reads, hash mismatch, unavailable historical state, shallow/deep reorg, and replay after rollback. Fail closed when a batch cannot be shown to represent one accepted block.

### Gate 3 — Specify provider failure semantics and resource controls

**Priority: High**

The current adapter accepts already-constructed observations; it does not implement RPC timeouts, rate limits, retries, provider failover, or error classification.

A live source boundary needs typed failure categories, such as transport timeout, rate limit, unavailable endpoint, malformed response, contract revert, unsupported historical block, and invalid decoded data. It also needs bounded request timeouts, concurrency limits, response-size limits, bounded retries with jitter where safe, circuit breaking, and explicit provider provenance.

Retries must not silently mix block references or turn a partial batch into a successful observation. Provider failover must preserve the requested chain and block identity.

**Required before adapter implementation:** define an error taxonomy and a bounded read policy. Keep all source access read-only. Add mock provider-contract tests for each failure category and ensure no failed read becomes a zero balance.

### Gate 4 — Define durable state and atomic checkpointing

**Priority: Blocker**

`state_store.py` serializes and restores dictionaries in memory. A round-trip test does not provide persistence, atomic writes, crash recovery, concurrency control, backup, or corruption recovery.

A real process restart can lose the latest accepted state unless an external caller persists the snapshot. Saving the monitor state separately from the observations and alert records could also create inconsistent checkpoints.

**Required before live operation:** choose a durable storage design and define an atomic commit boundary for:
- accepted observation/checkpoint;
- updated monitor state;
- alert intent and delivery/outbox record;
- block identity and processing status.

Specify schema migration, checksums or integrity validation, transactional write behavior, recovery after partial failure, retention, backup/restore, and single-writer or concurrency/locking semantics. Test process interruption at each commit boundary. Do not describe current snapshots as durable storage.

### Gate 5 — Decide alert outbox, retries, and provider idempotency

**Priority: Blocker**

The current engine advances the balance baseline before delivery handling. A failed delivery does not create a pending retry; an unchanged next balance will not automatically recreate the alert. The current alert attempt ID is deterministic for the single modeled attempt, but this is not provider-side deduplication.

Before a real sender exists, choose an explicit delivery model:
- durable outbox with bounded retry and backoff;
- operator-reviewed/manual retry; or
- documented no-retry behavior with accepted loss characteristics.

For any retry model, define stable alert identity, unique attempt identity, provider idempotency key support (if available), delivery timeout ambiguity, duplicate reconciliation, dead-letter handling, maximum attempts, and operator visibility. A timeout after a provider accepted a message must not be treated as proof that delivery failed.

**Required before notification integration:** test crash-after-send/before-ack, timeout with unknown provider outcome, repeated attempts, duplicate provider responses, exhausted retries, and recovery from an outbox checkpoint. Keep notification delivery separate from monitoring decisions.

### Gate 6 — Strengthen configuration and time semantics

**Priority: High**

The orchestrator validates positive finite threshold fractions and non-negative integer cooldowns. However, the contract still needs to define the meaning and bounds of those values in the monitored domain. Thresholds are relative fractions, but there is no explicit per-pool policy version or configuration provenance. The engine's zero-balance baseline behavior remains intentionally unchanged: zero-to-positive establishes a new baseline rather than generating a normal relative-change alert.

Timestamps are Unix seconds at the orchestration boundary, but they are supplied by the caller. There is no trusted clock source or explicit maximum observation age/future-skew policy. Equal timestamps across advancing blocks are accepted.

**Required before live operation:** document threshold units and accepted ranges; decide whether zero-balance behavior is acceptable for the intended metric; version configuration; define clock source, skew tolerance, stale/future observation rejection, and behavior during clock corrections. Add boundary tests for the selected policy. Do not change the Stage 4 algorithm implicitly inside a provider adapter.

### Gate 7 — Define observability, audit trail, and privacy controls

**Priority: High**

The repository currently has no operational logging, metrics, tracing, or audit-event contract. In a live monitor, operators need to distinguish a quiet market from a stalled poller, provider outage, invalid configuration, repeated read failures, delivery backlog, or stale state.

Define structured, bounded logs and metrics for poll cycles, per-pool read outcomes, accepted block identity, processing latency, state checkpoint status, alert decisions, delivery attempts, and provider health. Avoid logging credentials, authorization headers, private endpoint query strings, or unnecessary personal data. Sanitize provider error text and cap its length.

**Required before live operation:** establish redaction rules, retention/access policy, alerting on monitor health (not only pool movement), and an audit trail that links a decision to its source, block hash, configuration version, state checkpoint, and delivery record.

### Gate 8 — Operational safety and deployment controls

**Priority: High**

No production service should be introduced until operational controls are specified. At minimum:

- explicit dry-run mode as the default;
- allowlisted chains, pool addresses, and read-only methods;
- no wallet, signer, transaction, or token-approval capability in the monitor;
- least-privilege, scoped provider credentials stored outside source control;
- secret redaction and rotation procedures;
- resource ceilings for pools, requests, response sizes, retries, and runtime;
- health checks and graceful shutdown;
- circuit breakers and fail-closed behavior for invalid or inconsistent observations;
- controlled configuration changes with review and rollback;
- separation of test, staging, and production credentials and endpoints.

**Required before deployment:** a threat model, operational runbook, access review, and a dry-run acceptance test. This project remains read-only; no transaction capability is required for its monitoring purpose.

### Gate 9 — Expand verification beyond unit-level offline contracts

**Priority: High**

The reported 135-test acceptance is useful evidence for the current offline code. It is not a substitute for provider, persistence, and operational testing.

Before any live integration, add:
- property-based tests for state transitions and serialization invariants;
- fuzz tests for malformed provider payloads and identifiers;
- provider contract tests using deterministic local fixtures;
- reorg and block-hash consistency simulations;
- persistence crash/recovery and concurrent-writer tests;
- delivery outbox and idempotency tests;
- long-running soak tests for memory growth, resource limits, and repeated failures;
- an end-to-end staging dry-run with no notification side effects.

Record test environment, commit SHA, command, result, and fixture provenance. Keep live credentials and live endpoints out of ordinary unit tests.

## 4. Recommended implementation sequence

The safest next work remains specification-first and offline:

1. **Stage 5M — Provider-neutral chain identity and observation schema.** Define chain, block hash, pool/token identity, raw units, configuration version, provenance, and batch consistency. No provider calls.
2. **Stage 5N — Chain consistency and reorg simulation.** Add block-hash/finality/reorg state-machine fixtures and tests. No RPC.
3. **Stage 5O — Durable state and outbox design.** Select storage semantics, atomic checkpoint boundaries, recovery policy, and delivery retry/idempotency model. Keep the implementation mocked until the design is accepted.
4. **Stage 5P — Provider adapter contract and failure simulation.** Define typed provider errors, limits, timeouts, and failover rules using a fake provider only.
5. **Stage 5Q — Observability and operational threat model.** Define redaction, metrics, health signals, runbooks, dry-run controls, and access boundaries.
6. **Only after separate explicit review:** consider a narrowly scoped, read-only staging adapter. It should not include wallets, signing, transactions, or automatic notification delivery.

Each stage should have an explicit acceptance gate and regression tests. Do not combine these decisions into one large implementation change.

## 5. Final decision

**Stage 5L review: complete.**

**External integration readiness: NOT APPROVED.** The offline architecture is sufficiently structured to proceed with provider-neutral specifications and additional simulations, but the blockers around chain identity/finality, durable state, and alert delivery must be resolved before real providers or notifications are introduced.

No runtime source was changed in this stage. No live service was contacted. No production readiness, security certification, or equivalence to an original Stage 4 package is claimed.
