# Aerodrome Monitoring — Offline Simulation

## Purpose

A deterministic, offline reconstruction and staged integration simulation for pool-balance monitoring, alert contracts, state snapshots, and orchestration.

**Provenance:** This repository is a reconstructed offline simulator, not an exact copy of an original Stage 4 package and not a live Aerodrome integration.

## Safety and execution boundary

The project does not connect to blockchain RPC endpoints, Telegram, wallets, databases, or hosted infrastructure. It performs no transactions and sends no real notifications. Observation and delivery outcomes are supplied as local fixtures.

## Architecture

- `src/monitor_simulator.py`: Stage 4 deterministic monitoring state machine.
- `src/observation_adapter.py`: Stage 5B validation and normalization of mock observations.
- `src/alert_contract.py`: Stage 5C alert-intent, attempt, and result contract validation.
- `src/state_store.py`: Stage 5D/5H versioned JSON-compatible state serialization, restoration, and v1-to-v2 migration.
- `src/offline_orchestrator.py`: Stage 5E/5G/5H/5I offline cycle orchestration, boundary validation, and recovery/replay behavior.
- `src/chain_identity.py`: Stage 5M provider-neutral chain, block, pool, token, metric, configuration, and provenance schema.
- `tests/`: unit and integration-contract regression tests.
- `STAGE5_INTEGRATION_CONTRACT.md`: component boundaries and integration principles.
- `STAGE5E_ORCHESTRATION.md`: offline orchestration behavior and non-goals.
- `STAGE5F_INTEGRATION_AUDIT.md`: earlier static integration audit and findings.
- `STAGE5G_POLICY_DECISIONS.md`: accepted policy decisions and known limitations.
- `STAGE5H_STATE_INTEGRITY.md`: state schema migration and cross-cycle integrity rules.
- `STAGE5I_RECOVERY_REPLAY.md`: snapshot recovery, replay boundaries, and durability limitations.
- `STAGE5J_INTEGRATION_AUDIT.md`: end-to-end consistency audit and findings.
- `STAGE5K_BOUNDARY_HARDENING.md`: fixes for alert identity encoding, event-summary validation, and expected-pool iterable validation.
- `STAGE5L_INTEGRATION_READINESS_REVIEW.md`: read-only readiness gates and recommended sequence before any external integration.
- `STAGE5M_CHAIN_OBSERVATION_SCHEMA.md`: Stage 5M schema, validation guarantees, and deliberate boundaries.
- `AERODROME_PROJECT_BRIEF_FOR_LAUKI.md`: project history, current scope, architecture, limitations, and product questions for Lauki.
- `AERODROME_BASIC_POOL_EVENT_SPEC.md`: draft Basic Pool event ABI, attribution boundaries, raw volume and whale-signal semantics, factory discovery, and historical fixture contract for Lauki review.

## Core monitoring behavior

1. The first valid balance establishes a baseline.
2. Later polls compare balances against the stored baseline.
3. A threshold-crossing change may produce an alert intent.
4. Successful delivery advances the cooldown timestamp.
5. Failed delivery does not advance the cooldown timestamp.
6. The baseline advances even when delivery fails.
7. An unchanged balance does not automatically retry a failed delivery.
8. A missing/failed observation is represented as a read error, not as a zero balance.

Event summaries are contextual only and do not establish causation.

## Stage 5G/5H validation boundary

Callers should enter through `run_offline_cycle()`. The orchestration boundary validates configuration values, state and observation types, strictly increasing block numbers, configured pool identifiers, and explicit boolean mock delivery outcomes.

State schema v2 persists `last_observed_at`; legacy v1 snapshots remain readable and migrate with an unknown timestamp. Across cycles, observation timestamps may stay equal but cannot move backwards. State entries for pools absent from the active configuration are rejected. The Stage 4 polling decisions remain unchanged.

Zero-to-positive transitions retain the documented baseline-only behavior. Failed deliveries are recorded but do not create a retry queue or durable outbox.

## Stage 5I recovery and replay

Recovery tests cover continuation from a restored snapshot, rejection of a completed-block replay, deterministic identifiers from the same checkpoint, and caller-state immutability after rejected input. Local acceptance was confirmed on 2026-12-29: **122 tests passed** and Python compilation passed. Snapshots remain caller-managed values; no durable storage or exactly-once delivery is provided.

## Stage 5K boundary hardening

Stage 5K addresses all three Stage 5J findings: alert IDs now encode canonical structured components; event summaries are validated at the orchestration boundary; and expected-pool iterables are shape-checked, with duplicate and invalid IDs rejected. Regression tests cover each boundary. Local acceptance passed on 2026-12-29: **135 tests passed** and Python compilation passed.

## Stage 5J integration audit

The read-only end-to-end audit is documented in `STAGE5J_INTEGRATION_AUDIT.md`. It confirms the principal offline component connections and records three follow-up hardening items: unambiguous alert-ID encoding, event-summary input validation, and expected-pool iterable validation. No runtime code was changed in Stage 5J.

## Stage 5L integration-readiness review

Stage 5L completed a read-only architecture and operational review. External integration is **not approved**. The primary blockers are chain identity/finality and reorganization handling, durable atomic state/outbox storage, and an explicit alert retry/idempotency model. Additional gates cover provider failure semantics, configuration/time policy, observability, operational controls, and broader integration testing. The next recommended work is provider-neutral schema and simulation design; no live provider is required.

## Stage 5M chain identity schema

Stage 5M adds an additive, mock-only typed schema for chain namespace/reference, block number/hash/parent hash, pool and token contract identities, protocol/factory identity, metric unit/scale, configuration version, source provenance, and non-negative raw integer observations. EVM address syntax is validated and normalized to lowercase; this does not verify checksums or on-chain deployment. The schema is not yet wired to a provider or the legacy Stage 4 observation adapter. Chain finality and reorganization handling remain Stage 5N work.

## Validation

Latest confirmed local verification before Stage 5M (2026-12-29):

- `python -m pytest -q`: **135 passed**
- `python -m py_compile src/*.py tests/*.py`: **passed**

Stage 5M adds schema tests. Its acceptance is pending the user's local pull and validation; do not treat the new tests as passed until reported.

## Run locally

Requirements: Python 3.10 or newer and pytest.

```bash
python -m pytest -q
python -m py_compile src/*.py tests/*.py
```

## Current status

Stages 5G, 5H, 5I, and 5K have passed their reported local validation gates. Stage 5J's read-only audit is complete, Stage 5L's readiness review is complete, and Stage 5M's provider-neutral schema implementation is committed with local acceptance pending. External integration is not approved. This remains an offline simulation. Live providers, durable external storage, automatic retries, and production deployment are out of scope.
