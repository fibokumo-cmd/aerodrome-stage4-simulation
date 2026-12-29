# Stage 5H — State Integrity

**Status:** Accepted — 118 tests passed and Python compilation passed locally on 2026-12-29.  
**Scope:** Offline state validation, timestamp continuity, and snapshot compatibility.  
**Live integrations:** None.

## Changes

1. **Versioned state snapshots:** State schema is now version 2 and includes `last_observed_at`.
2. **Backward compatibility:** Version 1 snapshots remain readable. Their observation timestamp is unknown and migrates as `None`; the next accepted cycle records its timestamp in a v2 snapshot.
3. **Configuration-aware state validation:** The orchestrator rejects restored balance or alert-timestamp entries for pools absent from the active configuration.
4. **Cross-field invariant:** When a previous observation timestamp exists, no successful-alert timestamp may be later than it.
5. **Timestamp continuity:** Observation timestamps are nonnegative Unix seconds and may remain equal across successive blocks, but may not move backwards.
6. **State immutability:** Incoming state remains copied before orchestration; the returned snapshot contains the new observation timestamp.

## Compatibility and boundaries

- The Stage 4 polling algorithm and alert decisions are unchanged.
- `MonitorState` gains optional orchestration metadata, `last_observed_at`.
- The Stage 4 polling function does not interpret this field. The Stage 5 orchestrator sets it after a successful cycle.
- Existing v1 snapshots are accepted and upgraded on the next successful cycle.
- No database, file persistence, network, RPC, Telegram, wallet, retry queue, or production service is introduced.

## Validation added

- v1-to-v2 snapshot migration.
- v2 observation timestamp serialization and validation.
- Invalid timestamp rejection.
- Unknown state-pool rejection after configuration changes.
- Alert timestamp / last-observation cross-field invariant.
- Backwards timestamp rejection.
- Equal timestamps allowed for strictly advancing blocks.
- Continuation from a legacy v1 state.

## Acceptance results

Run from the repository root:

```bash
python -m pytest -q
python -m py_compile src/*.py tests/*.py
```

Reported local results on 2026-12-29:

- **118 passed**
- **Compilation passed**

Stage 5H is accepted for the offline simulator. No live integration or production readiness is implied.
