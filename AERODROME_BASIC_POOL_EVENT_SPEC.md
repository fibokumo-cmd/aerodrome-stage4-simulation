# Aerodrome Basic Pool Event Specification

**Status:** Draft v1 for external review  
**Scope:** Aerodrome Basic Pool (stable and volatile variants) on Base  
**Out of scope:** Slipstream / concentrated-liquidity pools, live ingestion, wallet ownership claims, transaction submission, and alert delivery  
**Purpose:** Agree on an event-level data contract before implementing a decoder or collecting historical fixtures.

## 1. Decision and scope

The first event decoder will target Aerodrome's Basic Pool implementation only. Aerodrome's contracts repository describes `Pool.sol` as the constant-product-style AMM implementation, with stable and volatile pool modes. Both modes use the same Basic Pool event interface and decoder shape; the pool's `stable` property remains part of its identity and configuration.

Slipstream is deliberately excluded from this first pass. Its concentrated-liquidity pool has a different event schema and position model and must receive a separate adapter/specification.

This is a source-code-based specification, not proof that a particular deployed address is an authentic/current Aerodrome deployment. Deployment addresses and factory versions must be verified from authoritative deployment records before any RPC query.

## 2. Authoritative source references

The following upstream sources were inspected for this draft:

- Aerodrome contracts repository: https://github.com/aerodrome-finance/contracts
- Basic Pool implementation: https://github.com/aerodrome-finance/contracts/blob/main/contracts/Pool.sol
- Basic Pool interface and event declarations: https://github.com/aerodrome-finance/contracts/blob/main/contracts/interfaces/IPool.sol
- Basic Pool factory implementation: https://github.com/aerodrome-finance/contracts/blob/main/contracts/factories/PoolFactory.sol
- Factory interface and `PoolCreated` declaration: https://github.com/aerodrome-finance/contracts/blob/main/contracts/interfaces/factories/IPoolFactory.sol
- Aerodrome documentation: https://aerodrome.finance/docs

The GitHub `main` branch is mutable. Before implementation, pin the reviewed source commit and verify the ABI against the exact deployed factory and pool implementation selected for Base.

## 3. Basic Pool event ABI

Event signatures below are written as canonical Solidity event declarations. Indexed status is explicit because it determines the topics/data layout for `eth_getLogs`.

### 3.1 Swap

```solidity
event Swap(
    address indexed sender,
    address indexed to,
    uint256 amount0In,
    uint256 amount1In,
    uint256 amount0Out,
    uint256 amount1Out
);
```

Interpretation from `Pool.swap()`:

- `sender`: `_msgSender()` at the pool call boundary. This is the immediate caller of the pool, often a router or another contract. Do not label it the end-user/trader by default.
- `to`: recipient of the output token transfer. It may be a router or an intermediate contract; do not use it as trader identity.
- `amount0In`, `amount1In`: gross input amounts observed by the pool before the pool's fee transfer is removed from the pool balance.
- `amount0Out`, `amount1Out`: output amounts sent by the pool.
- Amounts are raw token units. Decode as integers and retain them exactly; decimals are metadata for display/conversion only.

For each log, also retain transaction-level fields from the log envelope:

- `transaction_hash`
- `transaction_index`
- `log_index`
- `block_number`
- `block_hash`
- `transaction_from` (the transaction originator exposed by the transaction object, not a guaranteed beneficial owner)
- `pool_address`

Keep three address concepts distinct:

1. `transaction_from`: transaction originator.
2. `event_sender`: immediate caller recorded by the pool's event.
3. `recipient`: event's `to` address.

A transaction originator can be a smart account or relayer; an event sender can be a router; and the recipient can be another route hop. These are attribution clues, not proof of a human identity or beneficial ownership. Do not collapse them into a single `trader` field. If the product later exposes a convenience `actor_address`, its derivation and confidence must be explicit.

### 3.2 Mint

```solidity
event Mint(address indexed sender, uint256 amount0, uint256 amount1);
```

- `sender`: immediate caller of the pool's `mint()`, often a router.
- `amount0`, `amount1`: token amounts added to the pool for this liquidity mint.
- These values are raw token units.

The Mint event does not contain the LP-token recipient passed to `mint(address to)`. Decode the pool's ERC-20 `Transfer(address indexed from, address indexed to, uint256 value)` logs to observe LP-token issuance. On the first mint, the implementation permanently mints `MINIMUM_LIQUIDITY = 10**3` LP units to `address(1)`; the remaining liquidity is minted to the requested recipient. Do not interpret the `address(1)` transfer as a user deposit or beneficial owner. Transfer logs are separate evidence and should be joined by transaction and log order, not guessed from Mint.sender.

### 3.3 Burn

The pool is also the ERC-20 LP token contract. Decode its standard ERC-20 `Transfer(address indexed from, address indexed to, uint256 value)` logs alongside the protocol-specific Burn event. On a normal burn, LP tokens are transferred to the pool and then burned from the pool to `address(0)`. This provides LP-token movement evidence, but does not by itself prove beneficial ownership of a position.

```solidity
event Burn(
    address indexed sender,
    address indexed to,
    uint256 amount0,
    uint256 amount1
);
```

- `sender`: immediate caller of the pool's `burn()`.
- `to`: recipient of the underlying tokens returned by the burn.
- `amount0`, `amount1`: amounts returned, in raw token units.

The recipient is not necessarily the LP position owner. Preserve sender and recipient as separate fields.

### 3.4 Fees

```solidity
event Fees(address indexed sender, uint256 amount0, uint256 amount1);
```

- `sender`: immediate caller recorded by the pool.
- `amount0`, `amount1`: fee amounts transferred out of the pool's core balances to its PoolFees contract, in raw token units.
- In the Basic Pool `swap()` implementation, `_update0()` and/or `_update1()` emit Fees before the reserve update. The normal log sequence for a fee-charging swap is therefore `Fees` → `Sync` → `Swap`; a zero-fee swap may omit Fees.
- Fees is accounting context for a swap, not additional trading volume. Do not add Fees amounts to Swap input volume; doing so double-counts part of the input.
- Preserve Fees as its own event record and associate it with the surrounding pool/transaction/log sequence. Do not assume every Fees event necessarily corresponds to a Swap without checking the transaction's other logs and call context. The factory's `getFee(pool, stable)` returns the effective configured fee and supports per-pool custom overrides. If fee-rate metadata is collected, record the block reference and the exact read method. A block-end `eth_call` may not represent the fee configuration at an earlier transaction position in that same block; where this distinction matters, retain the Fees amounts as the authoritative realized-fee evidence and flag the configured-rate value as block-level context only.

### 3.5 Claim

```solidity
event Claim(address indexed sender, address indexed recipient, uint256 amount0, uint256 amount1);
```

- Records a claim of accumulated pool fees by a recipient.
- Preserve it in the activity/audit stream, but exclude it from swap volume and whale-swap calculations.

### 3.6 Sync

```solidity
event Sync(uint256 reserve0, uint256 reserve1);
```

- Both fields are raw reserve values after the pool's reserve update.
- Use Sync as reserve-state context, not as a trade or volume event.
- Do not count Sync as volume.

Ordering detail from the Basic Pool implementation: `_update()` emits `Sync`; the calling `mint()`, `burn()`, or `swap()` then emits its corresponding event. Within the same transaction, the Sync log therefore precedes the associated Mint/Burn/Swap log. LP-token Transfer logs are emitted at their own execution points: mint transfers occur before the Mint function's Sync, and burn transfers occur before the Burn function's Sync. Preserve the complete log sequence rather than grouping only by event type. The decoder should preserve log order and maintain reserve state by (block, transaction index, log index). For a fee-charging swap, the expected sequence is Fees → Sync → Swap. A prior Sync state is needed to calculate pre-event reserves for pool-relative sizing; the Sync emitted by the current operation is the post-update state. Multiple swaps against the same pool can occur in one transaction, so update the reserve state after each ordered log sequence, not once per transaction.



```solidity
event Transfer(address indexed from, address indexed to, uint256 value);
```

Filter Transfer logs emitted by the pool contract itself (the Basic Pool is also its LP ERC-20 token). Preserve `from`, `to`, and raw `value`. Relevant patterns include minting from `address(0)`, transferring LP tokens into the pool before a burn, and burning LP tokens from the pool to `address(0)`. On initial liquidity creation, the first `10**3` LP units are minted to `address(1)`; subsequent liquidity is minted to the requested recipient. Interpret these logs with the pool's Mint/Burn events and exact log order. They are LP-token accounting, not swap volume.

### 3.8 PoolCreated (factory)

```solidity
event PoolCreated(
    address indexed token0,
    address indexed token1,
    bool indexed stable,
    address pool,
    uint256
);
```

The fifth event argument is unnamed in the interface; the implementation emits `allPools.length` there. A decoder may expose it as `pool_count_at_creation`, while retaining the raw decoded value.

- `token0`, `token1`: canonical token ordering established by the factory.
- `stable`: true for stable pool mode, false for volatile pool mode.
- `pool`: newly created pool address.
- final uint256: pool count after creation in that factory's all-pools array.

Pool discovery should begin with verified factory `PoolCreated` logs, then validate discovered pool metadata (factory, tokens, stable flag) against the deployed pool contract. Do not hardcode an assumed complete pool list. Factory addresses themselves must come from authoritative Aerodrome deployment documentation/records and be pinned per deployment/version. The factory's deployed source exposes the implementation address; verify that it is the Basic Pool implementation selected for this ABI.

## 4. Pool identity and token metadata

### 4.1 Base deployment candidate

The Aerodrome contracts repository README deployment table currently lists the Basic PoolFactory on Base as:

`0x420DD381b31aEf6683db6B902084cB0FFECe40Da`

Source: https://github.com/aerodrome-finance/contracts#deployment

BaseScan currently reports this address as “Source Code Verified Exact Match” and identifies its implementation as `0xA4e46b4f701c62e14DF11B48dCe76A7d793CD6d7`. The official repository README lists the same factory address and Basic Pool implementation address. Sources: https://basescan.org/address/0x420DD381b31aEf6683db6B902084cB0FFECe40Da and https://github.com/aerodrome-finance/contracts#deployment.

For reproducibility, the repository snapshot inspected for this specification is pinned to Aerodrome contracts commit `1ba30815bba620f7e9faa34769ffd00c214c9b82` (2025-12-18): https://github.com/aerodrome-finance/contracts/tree/1ba30815bba620f7e9faa34769ffd00c214c9b82. This pins the source snapshot used for ABI review; it does not by itself prove that every source file in that commit is byte-for-byte the verified explorer source. Before treating the deployment/source match as final, compare the verified BaseScan source for the factory and implementation with this pinned snapshot. Also verify the selected pool's `factory()` returns this address and that the factory recognizes it via `isPool(pool)`.



A normalized pool record should include:

- `chain_id` (Base is 8453; chain namespace representation in the existing schema is `eip155:8453`)
- `factory_address`
- `pool_address`
- `protocol_family = aerodrome_basic`
- `pool_mode = stable | volatile`
- `token0_address`, `token1_address`
- `token0_decimals`, `token1_decimals`
- optional symbols as display metadata only
- source ABI/version and verification provenance

Token addresses and decimals must be checked against the pool's on-chain metadata and token contracts. Symbols are not unique identifiers. All calculations and persisted source values remain integer raw units.

## 5. Analytics semantics

### 5.1 Swap volume

The pool's `Swap.amount0In/amount1In` values are calculated from observed balances after output transfers and any callback, relative to the prior reserves less output. Consequently, input can include tokens transferred to the pool before the swap call, and can include repayment delivered during a flash-swap callback. It is not necessarily a clean measure of an end user's isolated transfer.

Preserve both input fields exactly. Flag unusual cases for separate handling when both input amounts are nonzero. Where transaction input is available, decode the pool's `swap()` call and flag non-empty callback `data`; the event log itself does not contain that field. These flags are diagnostic classifications, not grounds to discard the raw event.


The source of truth is the Swap event, not reserve deltas.

For each pool and time window (initial targets: 5 minutes, 1 hour, 24 hours), retain independent raw counters:

- `token0_amount_in_raw`
- `token1_amount_in_raw`
- `token0_amount_out_raw`
- `token1_amount_out_raw`
- `swap_count`

Do not add token0 and token1 raw amounts together. They are different assets and different units. Do not add input-side and output-side amounts together as a single volume number; that double-counts the same economic exchange.

For a conventional one-sided-input swap, a USD volume estimate can be calculated from the input amount using a separately sourced token price. Keep it as a separate field with price source, quote timestamp/block, and confidence/provenance. Do not manufacture USD values from token decimals or assume a token symbol implies a peg. If a swap has both input amounts nonzero or non-empty callback data, preserve all raw fields and classify it into a separate `unusual_flow` bucket. Count and display this bucket independently in the fixture-day summary. Do not include these records in the initial whale-candidate count; do not discard them. This is a provisional analytics policy for the first fixture review, not a claim that the events are invalid.

### 5.2 Whale candidate signal

A balance movement alone is not a whale trade. A first-pass whale candidate should be derived from a decoded Swap.

Candidate configurable rules:

- fixed notional threshold in a quote currency, when a trustworthy price is available; and/or
- pool-relative threshold based on the input amount compared with the corresponding **pre-swap** reserve.

Lauki suggested exploring a 1–2% reserve-relative threshold. This is a starting hypothesis for review, not an accepted global default. Thresholds must be configurable per pool and versioned.

Use distinct configurable threshold policies for stable and volatile pools. A fixed 1–2% reserve ratio should not be treated as a universal threshold: stable and volatile curves have different price-impact behavior. The first implementation may use separate mode-specific reserve-ratio thresholds; a later refinement can use estimated price impact based on the pool's stable/volatile invariant and pre-swap state. Store the policy version and pool mode with every signal.

For a normal one-sided-input swap, the pool-relative ratio is:

`input_amount_raw / pre_swap_reserve_of_input_token`

Use raw integer/rational arithmetic; avoid floating-point conversion in the source pipeline. The pre-swap reserve must be reconstructed from the preceding reserve state, not taken from the post-swap Sync emitted by the same operation.

The signal means “large swap relative to this pool under this rule.” It does not prove that the actor is a whale across the market, that the trade was directional accumulation/distribution, or that the transaction originator is the beneficial trader.

### 5.3 Liquidity events are not swaps

Mint and Burn events should be classified as liquidity additions/removals, not trading volume. Keep them in a separate activity stream. This prevents LP deposits and withdrawals from being mislabeled as buy/sell pressure or swap volume.

## 6. Event identity, ordering, and deduplication

Use a stable event key:

`(chain_id, block_hash, transaction_hash, log_index)`

Also retain `block_number` and `transaction_index` for ordering. A transaction can emit multiple pool logs, so transaction hash alone is not a unique event key.

The same event may be observed more than once by a provider. Deduplicate by the event key, but do not discard conflicting payloads silently: record the conflict and source provenance.

For fixture files, store the raw RPC log envelope and the decoded normalized record side by side. Fixtures must include the chain, queried contract address, block range, query time, provider/source label, and pinned ABI/source revision. Redact provider credentials and never commit API keys.

## 7. Read-only historical collection boundary

The later fixture-collection step may use only read methods such as `eth_getLogs` and read-only metadata calls. It must not submit transactions or request signatures.

Before collection:

1. Verify the Base chain identity.
2. Verify the chosen Aerodrome Basic Pool factory address and deployment/version from official records.
3. Select one Basic Pool from factory-discovered pools and independently verify its factory/tokens/mode.
4. Choose a bounded historical block interval representing approximately one day, with provider range limits respected. Let `start_block` be the first block in the interval.
5. **Seed the reserve state for every selected pool with `getReserves()` via read-only `eth_call` at `start_block - 1`.** Store the returned `reserve0` and `reserve1` as a dedicated seed row, together with the pool address, chain ID, seed block number (`start_block - 1`), and the seed block hash when available. Treat this row as the pre-range reserve state. Process all fixture logs in canonical `(block_number, transaction_index, log_index)` order, updating reserve state from each applicable `Sync`. This gives the first in-range Swap a defined pre-swap reserve; do not substitute the first in-range Sync, because that is post-operation state.
6. Query the selected pool for Swap, Mint, Burn, Fees, Claim, Sync, and ERC-20 Transfer logs. Include the factory's PoolCreated event when discovering pools.
7. Preserve raw responses as local fixtures; do not publish provider credentials. For Swap records, optionally enrich with transaction input so the decoder can flag non-empty `data` supplied to the pool's `swap()` call. The event alone does not expose the `data` bytes.
8. Record whether the provider supports a safe block tag. If using a recent range, use an explicit conservative block lag and record the exact block/hash boundary. Historical fixture analysis should be repeatable from saved logs without an RPC connection.

A reorg/finality policy is still required before a continuous service. For this initial historical fixture exercise, record block hashes and avoid treating the newest unfinalized range as immutable.

## 8. Decoder output contract (proposed)

A normalized log record should contain:

- `schema_version`
- `chain_id`
- `event_type` (`swap`, `mint`, `burn`, `fees`, `claim`, `sync`, `transfer`, `pool_created`)
- `flow_classification` (where applicable; e.g. `standard_swap` or `unusual_flow`; unusual-flow swaps remain stored and separately counted, but are excluded from the initial whale-candidate count)
- `pool_address` (nullable for factory PoolCreated)
- `factory_address` (where applicable)
- `token0_address`, `token1_address` (where known)
- `stable` (where known)
- `sender`, `recipient` (only where defined by that event)
- all event-specific raw integer amounts (including Fees and Claim; never mix them into swap volume)
- ERC-20 LP-token Transfer fields (`from`, `to`, `value`) for the pool contract
- `transaction_from` (enrichment from transaction lookup, not the log itself)
- `transaction_hash`, `transaction_index`, `log_index`
- `block_number`, `block_hash`
- `observed_at` and source/provenance metadata

Missing or unavailable enrichment must remain null/explicitly unavailable; never substitute a guessed address or zero amount.

## 9. Explicit non-goals for v1

- Slipstream event decoding.
- Wallet identity resolution or claims about beneficial ownership.
- Swap intent classification as buy/sell without a separately defined token-relative convention.
- USD valuation without a documented price source and timestamp.
- A production indexer, live polling service, dashboard, or notification integration.
- Rewriting the existing Stage 4 simulator before the event contract is reviewed.

## 10. Review outcome and remaining decisions

Lauki's text-only review confirmed the five original event signatures and indexed fields against Aerodrome's `Pool.sol`, `IPool.sol`, and `PoolFactory.sol`. The following additions are incorporated from that review: Fees and Claim events, LP-token Transfer logs, reserve seeding, per-log reserve chaining for multi-swap transactions, unusual-input/flash-callback flags, separate stable/volatile threshold policies, and the Base PoolFactory deployment candidate.

Remaining verification gates before the fixture pass:

1. Match the deployed Base PoolFactory and Basic Pool implementation to verified BaseScan source/bytecode and pin the corresponding repository commit.
2. Choose a pool discovered from that verified factory and validate its `factory()`, `token0()`, `token1()`, `stable()`, and factory `isPool()` result.
3. Establish the one-day block interval and execute the specified `getReserves()` seed at `start_block - 1` for each selected pool.
4. Use read-only RPC methods only; store raw logs and provenance locally.

## 11. Review outcome and remaining implementation gates

Please review this specification before implementation, especially:

1. Are the Basic Pool event signatures and indexed fields correct for the deployed Aerodrome version we should target?
2. Is the interpretation of `sender`, `to`, and transaction originator appropriately cautious?
3. Are the proposed raw volume counters and USD valuation separation sound?
4. Confirm the fixture-day summary reports `unusual_flow` separately and excludes that bucket from the initial whale-candidate count.
5. Is the reserve-relative whale ratio based on reconstructed pre-swap reserves the right first-pass rule?
6. Are there additional Basic Pool events or edge cases that should be captured in the first fixture set?
7. Which authoritative deployment registry/source should pin the exact Base factory address and implementation version?

The event contract is ready for a bounded, read-only fixture collection pass once the deployment and pool checks above are completed, including the explicit `start_block - 1` reserve seed for each pool. Decoder implementation and continuous ingestion remain gated on fixture inspection.
