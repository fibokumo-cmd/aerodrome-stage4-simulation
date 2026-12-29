# Integration and Validation Report

## Project identity

This repository is a reconstructed offline monitoring simulator. It is not an exact copy of an original Stage 4 package and has not been verified against a live Aerodrome deployment.

## Implemented stages

- **Stage 4:** deterministic monitoring state machine and baseline regression tests.
- **Stage 5A:** integration contract and component boundaries.
- **Stage 5B:** mock observation adapter with strict input normalization.
- **Stage 5C:** alert intent, delivery attempt, and delivery result contract.
- **Stage 5D:** versioned in-memory state serialization and restoration.
- **Stage 5E:** deterministic offline orchestration.
- **Stage 5F:** static integration audit documenting unresolved risks.
- **Stage 5G:** conservative policy decisions and orchestration-boundary validation.
- **Stage 5H:** state schema v2, legacy v1 migration, configuration-aware state validation, and cross-cycle timestamp continuity.
- **Stage 5I:** offline recovery/replay tests for restored continuation, duplicate completed-block rejection, deterministic identifiers, and failure isolation.

## Stage 5I status

Stage 5I recovery/replay tests and documentation are committed. Local acceptance is pending. The stage adds no runtime integration or persistence layer; snapshots remain caller-managed values and deterministic identifiers do not provide provider-side idempotency.

## Latest local validation

On 2026-12-29, after fast-forwarding local `main` to commit `7480f27`:

- `python -m pytest -q`: **118 passed**
- `python -m py_compile src/*.py tests/*.py`: **passed**

## Stage 5H acceptance

**Stage 5H is accepted for the offline simulator** based on the reported local test and compilation results.

The changes include:

- Persisting `last_observed_at` in schema v2.
- Reading schema v1 snapshots and migrating them with an unknown observation timestamp.
- Rejecting state mappings that reference pools outside the active configuration.
- Rejecting alert timestamps later than the recorded last observation.
- Rejecting backwards observation timestamps while permitting equal timestamps on later blocks.
- Retaining caller-state immutability and leaving Stage 4 poll decisions unchanged.

## Known limitations

- Zero-to-positive balance transitions establish a new baseline rather than triggering an alert.
- Failed delivery does not create a retryable pending alert or durable outbox.
- A migrated v1 snapshot has no prior observation timestamp, so timestamp continuity begins with its first successful v2 cycle.
- The simulator has no live RPC, Telegram, wallet, database, external storage, or production deployment.

## Conclusion

Stages 5G and 5H have passed their reported local validation gates. Stage 5I is awaiting local validation. Further work should remain offline and test-driven. No live integration is authorized or implied by this report.
