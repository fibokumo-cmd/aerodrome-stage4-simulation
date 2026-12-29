# Stage 5E — Offline Orchestration

**Status:** Implemented; awaiting local test-suite verification  
**Scope:** Offline orchestration with synthetic observations and explicit mock delivery outcomes

## Purpose

Stage 5E connects the existing Stage 5 components into one deterministic cycle without changing the Stage 4 monitoring engine.

## Flow

1. Validate and copy the incoming versioned monitor state.
2. Adapt an observation batch, preserving successful raw balances and separating read errors.
3. Pass normalized balances, block number, observation timestamp and explicit mock delivery outcomes to the existing `poll()` engine.
4. Convert threshold-qualified outcomes with explicit success/failure values into validated alert-intent, attempt and result records.
5. Serialize the resulting state and verify that the snapshot can be restored.

## Interface

`run_offline_cycle(configs, state, batch, delivery_outcomes=None, event_summaries=None)`

- `configs`: configured `PoolConfig` values.
- `state`: current `MonitorState`; the caller's object is not mutated.
- `batch`: an `ObservationBatch` containing synthetic or fixture data.
- `delivery_outcomes`: optional mapping of configured pool names to booleans. Missing entries suppress delivery; supplied values represent mock outcomes only.
- `event_summaries`: optional contextual metadata; never evidence of causation.

The result contains the adapted observation, engine poll result, validated delivery records and a versioned state snapshot.

## Determinism and identifiers

Alert and attempt identifiers are derived from the source identifier, block number and pool identifier. Attempt and completion timestamps use the observation timestamp as a deterministic fixture timestamp. This is a test contract, not a claim about real provider latency.

## Explicit non-goals

- No RPC or blockchain access.
- No notification sending or automatic retry.
- No database, disk persistence or background worker.
- No wallet, signing, transaction or production deployment.
- No changes to Stage 4 engine semantics.

## Known limitation

The orchestrator faithfully composes current component contracts; it does not resolve their documented policy gaps, including zero-balance handling, duplicate-block policy, configuration validation or retry semantics. Those require separately reviewed decisions and tests before any live adapter is considered.
