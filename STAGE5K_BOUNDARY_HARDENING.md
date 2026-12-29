# Stage 5K — Integration Boundary Hardening

**Status:** Accepted; local validation passed on 2026-12-29.  
**Scope:** Address Stage 5J findings J-01, J-02, and J-03.  
**Stage 4 monitoring engine:** Unchanged.  
**Live integrations:** None.

## J-01 — Unambiguous alert identity

Alert IDs now use a versioned prefix and URL-safe Base64 encoding of a canonical JSON tuple containing source, block number, and pool ID. This avoids ambiguity caused by concatenating unrestricted source and pool strings with delimiters.

Attempt IDs remain deterministically derived from the alert ID. This is local identifier construction only; it does not provide provider-side idempotency or exactly-once delivery.

Regression coverage constructs two distinct source/block/pool tuples that would collide under the former delimiter-concatenated representation and verifies that their IDs differ.

## J-02 — Event-summary validation

The orchestration boundary now validates event summaries before observation adaptation or monitoring:

- The value must be a dictionary when supplied.
- Keys must be non-empty strings naming configured pools.
- Each value must be a tuple.
- Unknown pool IDs and malformed values are rejected even when the current observation would not trigger an alert.

Event summaries remain contextual metadata. They do not establish causation, affect threshold calculations, or change alert policy. The Stage 4 poller itself is unchanged.

## J-03 — Expected-pool iterable validation

The observation adapter now rejects strings and byte sequences as collection inputs, rejects non-iterables with a consistent ValueError, validates every member as a non-empty string, and rejects duplicate IDs. General iterables such as generators remain supported.

Missing expected pools continue to become explicit read errors and are never converted to zero balances.

## Validation added

- Adversarial alert-ID component-boundary collision test.
- Event-summary container, key, unknown-pool, and tuple-shape tests.
- Validation-before-alert test for event summaries.
- Expected-pool string, bytes, non-iterable, blank-member, null-member, and duplicate-member tests.
- Generator acceptance test.

## Acceptance commands

Run from the repository root:

    python -m pytest -q
    python -m py_compile src/*.py tests/*.py

Acceptance result (2026-12-29, commit `1afc1cd`): `python -m pytest -q` reported **135 passed**; `python -m py_compile src/*.py tests/*.py` passed.

## Boundaries

No network, RPC, Telegram, wallet, database, persistent file storage, queue, retry mechanism, or production service has been added. Stage 4 monitoring behavior and delivery policy remain unchanged.
