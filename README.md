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
- `src/state_store.py`: Stage 5D versioned JSON-compatible state serialization and restoration.
- `src/offline_orchestrator.py`: Stage 5E/5G offline cycle orchestration and boundary validation.
- `tests/`: unit and integration-contract regression tests.
- `STAGE5_INTEGRATION_CONTRACT.md`: component boundaries and integration principles.
- `STAGE5E_ORCHESTRATION.md`: offline orchestration behavior and non-goals.
- `STAGE5F_INTEGRATION_AUDIT.md`: static integration audit and findings.
- `STAGE5G_POLICY_DECISIONS.md`: accepted policy decisions and known limitations.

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

## Stage 5G validation boundary

Callers should enter through `run_offline_cycle()`. It validates configuration values, state and observation types, strictly increasing block numbers, nonnegative Unix-second observation timestamps, configured pool identifiers, and explicit boolean mock delivery outcomes before running the unchanged Stage 4 engine.

The orchestration layer rejects duplicate or stale blocks and unexpected pool IDs. Missing configured pools remain explicit read failures. Zero-to-positive transitions retain the documented baseline-only behavior. Failed deliveries are recorded but do not create a retry queue or durable outbox.

## Validation

Latest local verification after synchronizing `main`:

- `python -m pytest -q`: **107 passed**
- `python -m py_compile src/*.py tests/*.py`: **passed**

## Run locally

Requirements: Python 3.10 or newer and pytest.

```bash
python -m pytest -q
python -m py_compile src/*.py tests/*.py
```

## Current status

Stage 5G policy and validation work is locally verified. This remains an offline simulation. Live providers, durable external storage, automatic retries, and production deployment are out of scope.
