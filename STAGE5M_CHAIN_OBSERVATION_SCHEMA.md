# Stage 5M — Provider-Neutral Chain Identity and Observation Schema

**Status:** implementation complete; local acceptance pending.  
**Execution boundary:** synthetic fixtures only. No RPC, provider, wallet, transaction, notification, database, or external storage access.

## Objective

Define an unambiguous identity for the chain, block, pool, tokens, metric, configuration, and source provenance associated with each observation. This addresses the Stage 5L finding that a numeric block height and pool label alone are insufficient to identify reproducible chain data.

## Schema

The version-1 contract is implemented in `src/chain_identity.py`:

- `ChainRef`: namespace plus reference. Base is represented as `eip155:8453`; the type is not hard-coded to Base.
- `BlockRef`: non-negative block number, block hash, and parent hash. Hashes must be 32-byte hexadecimal values.
- `TokenIdentity`: EVM contract address and decimals. Token symbols are deliberately not identity fields.
- `PoolIdentity`: chain, pool address, protocol identifier, factory address, and ordered token0/token1 identities.
- `MetricSpec`: metric identifier, unit, and decimal scale. It makes no claim that a metric is TVL, volume, or a reserve unless its producer defines that meaning.
- `ObservationProvenance`: source, adapter name/version, and fixture identifier.
- `PoolMetricObservation`: pool + metric + non-negative raw integer value.
- `ChainObservationBatch`: one chain, one block reference, Unix-seconds observation time, configuration version, provenance, and a non-empty tuple of observations.

## Validation guarantees

- EVM addresses are syntax-checked and normalized to lowercase for case-insensitive identity comparison. This is not EIP-55 checksum verification and does not prove a contract exists.
- Block and parent hashes must be 32-byte hex values.
- Numeric fields reject booleans, floats, strings, and negative values where integer units are required.
- Token and metric decimal scales are bounded to 0–255.
- Every pool in a batch must belong to the batch chain.
- Duplicate pool/metric entries in a batch are rejected.
- Token addresses on a pool must be distinct.
- Schema version is explicit and unsupported versions are rejected.
- Raw integer values are retained; no floating-point conversion is performed.

## Deliberate boundaries and unresolved semantics

1. The schema does not verify that a pool belongs to the stated factory or protocol.
2. It does not verify token ordering against deployed contract storage.
3. It does not establish that a metric is reserve, TVL, swap volume, liquidity, or whale activity. Metric semantics and extraction rules must be specified against authoritative contract/event definitions before a live adapter exists.
4. A block hash and parent hash are recorded, but this stage does not implement finality, canonical-chain checks, reorg rollback, or replacement-branch processing. Those belong to Stage 5N.
5. The existing `ObservationBatch` and Stage 4 poll engine remain unchanged. The new schema is an additive provider-neutral contract, not yet wired to an RPC source.
6. The schema does not provide durable storage, retries, delivery idempotency, or operational monitoring.

## Base example

A synthetic fixture can identify Base as `ChainRef("eip155", "8453")`, attach a block number/hash/parent hash, identify a pool by address + protocol + factory + token contracts, and report a metric as a raw integer with explicit unit and decimal scale. Addresses and hashes in tests are placeholders, not Aerodrome deployment addresses.

## Acceptance

Run:

```bash
python -m pytest -q
python -m py_compile src/*.py tests/*.py
```

Stage 5M is accepted only after the local regression suite and compilation pass. No live chain data is used or implied.
