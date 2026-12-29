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

Important limitation: this event does not contain the LP-token recipient passed to `mint(address to)`. It is therefore not sufficient on its own to attribute the liquidity position to a wallet. LP-token Transfer logs and/or transaction-level context are separate evidence and must not be guessed from `sender`.

### 3.3 Burn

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

### 3.4 Sync

```solidity
event Sync(uint256 reserve0, uint256 reserve1);
```

- Both fields are raw reserve values after the pool's reserve update.
- Use Sync as reserve-state context, not as a trade or volume event.
- Do not count Sync as volume.

Ordering detail from the Basic Pool implementation: `_update()` emits `Sync`; the calling `mint()`, `burn()`, or `swap()` then emits its corresponding event. Within the same transaction, the Sync log therefore precedes the associated Mint/Burn/Swap log. The decoder should preserve log order and maintain reserve state by (block, transaction index, log index). A prior Sync state is needed to calculate pre-event reserves for pool-relative sizing; the Sync emitted by the current operation is the post-update state.

### 3.5 PoolCreated (factory)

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

Pool discovery should begin with verified factory `PoolCreated` logs, then validate discovered pool metadata (factory, tokens, stable flag) against the deployed pool contract. Do not hardcode an assumed complete pool list. Factory addresses themselves must come from authoritative Aerodrome deployment documentation/records and be pinned per deployment/version.

## 4. Pool identity and token metadata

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

The source of truth is the Swap event, not reserve deltas.

For each pool and time window (initial targets: 5 minutes, 1 hour, 24 hours), retain independent raw counters:

- `token0_amount_in_raw`
- `token1_amount_in_raw`
- `token0_amount_out_raw`
- `token1_amount_out_raw`
- `swap_count`

Do not add token0 and token1 raw amounts together. They are different assets and different units. Do not add input-side and output-side amounts together as a single volume number; that double-counts the same economic exchange.

For a conventional one-sided-input swap, a USD volume estimate can be calculated from the input amount using a separately sourced token price. Keep it as a separate field with price source, quote timestamp/block, and confidence/provenance. Do not manufacture USD values from token decimals or assume a token symbol implies a peg. If a swap has both input amounts nonzero or otherwise unusual flow, preserve all raw fields and mark the valuation classification for explicit handling rather than silently summing both sides.

### 5.2 Whale candidate signal

A balance movement alone is not a whale trade. A first-pass whale candidate should be derived from a decoded Swap.

Candidate configurable rules:

- fixed notional threshold in a quote currency, when a trustworthy price is available; and/or
- pool-relative threshold based on the input amount compared with the corresponding **pre-swap** reserve.

Lauki suggested exploring a 1–2% reserve-relative threshold. This is a starting hypothesis for review, not an accepted global default. Thresholds must be configurable per pool and versioned.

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
4. Choose a bounded historical block interval representing approximately one day, with provider range limits respected.
5. Query factory PoolCreated only if needed for discovery, then query the selected pool for Swap, Mint, Burn and Sync logs.
6. Preserve raw responses as local fixtures; do not publish provider credentials.
7. Record whether the provider supports a safe block tag. If using a recent range, use an explicit conservative block lag and record the exact block/hash boundary. Historical fixture analysis should be repeatable from saved logs without an RPC connection.

A reorg/finality policy is still required before a continuous service. For this initial historical fixture exercise, record block hashes and avoid treating the newest unfinalized range as immutable.

## 8. Decoder output contract (proposed)

A normalized log record should contain:

- `schema_version`
- `chain_id`
- `event_type` (`swap`, `mint`, `burn`, `sync`, `pool_created`)
- `pool_address` (nullable for factory PoolCreated)
- `factory_address` (where applicable)
- `token0_address`, `token1_address` (where known)
- `stable` (where known)
- `sender`, `recipient` (only where defined by that event)
- all event-specific raw integer amounts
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

## 10. Review questions for Lauki

Please review this specification before implementation, especially:

1. Are the Basic Pool event signatures and indexed fields correct for the deployed Aerodrome version we should target?
2. Is the interpretation of `sender`, `to`, and transaction originator appropriately cautious?
3. Are the proposed raw volume counters and USD valuation separation sound?
4. Is the reserve-relative whale ratio based on reconstructed pre-swap reserves the right first-pass rule?
5. Are there additional Basic Pool events or edge cases that should be captured in the first fixture set?
6. Which authoritative deployment registry/source should pin the exact Base factory address and implementation version?

No decoder or live data integration should be built until this review and deployment selection are complete.
