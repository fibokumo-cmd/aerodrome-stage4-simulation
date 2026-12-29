# Stage 5I — Recovery and Replay Validation

**Status:** Implemented; local acceptance validation pending.  
**Scope:** Offline snapshot recovery, completed-block replay rejection, deterministic identity, and failure isolation.  
**Live integrations:** None.

## Recovery model

The simulator exposes a versioned state snapshot as a return value. A caller can retain that snapshot outside the current process and later pass a restored state into the next offline cycle. This stage tests the state transition contract; it does not add a file store, database, transaction log, or other persistence mechanism.

## Validated scenarios

1. **Continue after restoration:** restore a completed cycle's snapshot and process the next strictly increasing block.
2. **Reject completed-block replay:** after restoring a snapshot whose `last_block` is already committed in that snapshot, processing the same block is rejected by the orchestration boundary.
3. **Stable deterministic identity:** replaying the same synthetic input from the same pre-cycle checkpoint produces the same alert and attempt identifiers.
4. **Failure isolation:** rejected orchestration input leaves the caller's checkpoint state unchanged.

## Important limits

- A returned snapshot is only an in-memory value until the caller stores it. The simulator itself does not guarantee durable recovery after process termination.
- If a cycle completes but its returned snapshot is not retained, the simulator cannot know that the cycle completed. Re-running from an older checkpoint may reproduce the same deterministic alert identifiers.
- Deterministic identifiers are not an external idempotency guarantee. No provider-side deduplication, durable outbox, or exactly-once delivery is implemented.
- Delivery failures remain recorded mock outcomes and do not create automatic retries.
- The Stage 4 polling algorithm and alert decisions remain unchanged.
- No RPC, Telegram, wallet, database, file persistence, queue, or production service is introduced.

## Acceptance commands

Run from the repository root:

    python -m pytest -q
    python -m py_compile src/*.py tests/*.py

Acceptance is pending the local test and compilation results after pulling the Stage 5I commits.
