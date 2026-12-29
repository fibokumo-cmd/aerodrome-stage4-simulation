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

## Latest completed local validation

Stage 5G was locally verified on 2026-12-29:

- `python -m pytest -q`: **107 passed**
- `python -m py_compile src/*.py tests/*.py`: **passed**

## Stage 5H implementation status

Stage 5H code, tests, and its specification have been committed to `main`. The changes include:

- Persisting `last_observed_at` in schema v2.
- Reading schema v1 snapshots and migrating them with an unknown observation timestamp.
- Rejecting state mappings that reference pools outside the active configuration.
- Rejecting alert timestamps later than the recorded last observation.
- Rejecting backwards observation timestamps while permitting equal timestamps on later blocks.
- Retaining caller-state immutability and leaving Stage 4 poll decisions unchanged.

**Stage 5H is not yet accepted.** The full local test suite and compilation checks must pass after pulling the commits.

## Known limitations

- Zero-to-positive balance transitions establish a new baseline rather than triggering an alert.
- Failed delivery does not create a retryable pending alert or durable outbox.
- A migrated v1 snapshot has no prior observation timestamp, so timestamp continuity begins with its first successful v2 cycle.
- The simulator has no live RPC, Telegram, wallet, database, external storage, or production deployment.

## Conclusion

Stage 5G has passed its reported local validation gate. Stage 5H remains pending local verification. Further work should remain offline and test-driven. No live integration is authorized or implied by this report.
