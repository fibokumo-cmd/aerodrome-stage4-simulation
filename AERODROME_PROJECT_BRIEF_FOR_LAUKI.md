# Aerodrome Project Brief for Lauki

**Prepared:** 2026-12-29  
**Repository:** https://github.com/fibokumo-cmd/aerodrome-stage4-simulation  
**Current project type:** offline monitoring simulator and staged integration-design project  
**Important provenance statement:** this repository is a reconstructed offline simulator. It is not an exact copy of an original Stage 4 package, is not connected to Aerodrome or Base RPC, and has not been validated against live Aerodrome deployments.

## 1. Why this project exists

The original motivation was to build on Base around Aerodrome-related market intelligence, particularly:

- **Whale tracking:** observe meaningful pool/token balance or liquidity movements and identify activity worth investigating.
- **Volume tracking:** monitor changes in trading activity and surface notable movement over time.
- **Monitoring and alerting:** turn chain observations into consistent, explainable signals rather than relying on manual observation alone.

Lauki encouraged the builder to explore building on Base in this direction. The current repository should be understood as the engineering foundation that was developed around a monitoring pipeline—not as a finished whale tracker, volume analytics product, or deployed Aerodrome bot.

The first reconstructed engine models pool-balance monitoring with threshold-based change detection. It does not yet decode Aerodrome swap events, attribute trades to wallets, classify whales, compute rolling volume, or identify trader intent. Those are future domain capabilities requiring explicit metric definitions and chain data sources.

## 2. Genesis — the earlier Railway Aerodrome/Base build

The offline simulator did not begin the project. The earlier Genesis was a working-code exploration hosted through Railway in two Railway projects:

- **`sweet-alignment`** — Railway project created 2026-03-20.
- **`vigilant-connection`** — second Railway project created 2026-03-20.
- Both used the Railway service `aerodrome-base-`, production environment, region `us-west2`.
- Both pointed to the GitHub repository `kumo7890/aerodrome-base-`, branch `main`.
- They were duplicate/parallel hosting attempts around the same evolving Aerodrome/Base bot, not two separate analytics products.

### What the Genesis build attempted

The repository history and deployment commit messages show a progression through:

1. An Aerodrome Base alert bot that queried pool balances/reserves.
2. Price calculation and token/pool lookup fixes.
3. Whale-alert rules and monitoring of five pools.
4. RPC handling and fallback improvements.
5. Experiments switching data acquisition to The Graph and DexScreener.
6. A later refactor from an Aerodrome Base Alert Bot into a Whale Alert Bot.
7. Wallet-tracking additions and revised alert messaging.

The remembered source layout included:

- `main.py` — Python bot entry point (earlier work also used the name `aerodrome_alert_bot.py`).
- `requirements.txt` — Python dependencies.
- `index.html` — browser-facing pool/analytics dashboard with local alert rules.
- `Dockerfile.txt`, `railway.toml.txt`, `render.yaml.txt`, and `vercel.json` — deployment/configuration artifacts. The `.txt` suffixes on Docker/Railway/Render files were a deployment concern because platform tooling expects conventional filenames; the Docker entrypoint was also previously noted as potentially stale.

The bot's intended capabilities included reading Base pool data, observing reserve changes, producing Telegram alerts, and attempting wallet attribution. The dashboard was a separate presentation surface for pool reserves and alert rules. These are historical implementation intentions and repository features; they should not be interpreted as proof that every feature worked reliably in production.

### Railway deployment evidence and current status

A live read of the connected Railway account on 2026-12-29 confirmed both project records and their production services. The deployment history contains multiple revisions of the same repository. Examples of recorded commit messages include:

- `50dc9ec` — fixed price-calculation refactor.
- `1d56772` — whale alerts, price-calculation fixes, polling and pool-search changes.
- `f1519b3` — The Graph data-source experiment.
- `b520213` — DexScreener pool-data experiment.
- `f6fcf42` — five-pool monitoring, whale detection and RPC fallback work.
- `15cf31f` — refactor from Aerodrome Base Alert Bot to Whale Alert Bot.
- `ba5c6b8` — wallet-tracking enhancement and alert-message changes.

**Current Railway status at the time of inspection:** the two Railway projects and their service records still exist, but the deployment records returned for both projects were in `REMOVED` status. No active deployment URL was returned. Therefore, the historical Railway work is real project history, but this inspection does not establish that the bot is currently running.

### How Genesis relates to the current simulator

The lineage is:

`Base/Aerodrome bot + dashboard (Railway Genesis)`
→ `monitoring behavior isolated and reconstructed offline`
→ `Stage 5 integration contracts, validation, state, orchestration and audits`
→ `Stage 5M provider-neutral chain identity schema`
→ `future chain-consistent, provider-backed analytics`.

The current `aerodrome-stage4-simulation` repository is a separate reconstruction/hardening effort. It should not be represented as the same source tree as `kumo7890/aerodrome-base-`, nor as a direct continuation that has already integrated the earlier bot's live RPC, Telegram or dashboard code. The two codebases should be compared and reconciled deliberately before any attempt to merge or revive the Genesis implementation.

## 3. What the current repository is

Repository: `fibokumo-cmd/aerodrome-stage4-simulation`

It is a Python 3.10+ offline simulator. Inputs are synthetic fixtures; outcomes are deterministic; tests run without external services.

The repository was created to preserve and progressively harden a monitoring design while keeping provider integration separate from the core decision logic. It should not be described as an official Aerodrome repository or an implementation supplied by Aerodrome.

## 4. Current architecture

### Stage 4 — monitoring state machine

Core file: `src/monitor_simulator.py`

Conceptual flow:

1. First valid pool balance establishes a baseline.
2. Later observations are compared with the stored baseline.
3. A relative threshold crossing can produce an alert decision.
4. Successful delivery advances the cooldown timestamp.
5. Failed delivery does not advance cooldown.
6. The baseline still advances after a failed delivery.
7. A missing/failed read is not converted to zero.
8. An unchanged later balance does not automatically retry a failed alert.

This is a deterministic state machine, not a live polling service.

### Stage 5A — integration contract

Defines component boundaries and principles: source observation, monitoring engine, alert-delivery adapter, and state storage should be separate. Inputs should be normalized, raw integer units retained, partial failures explicit, and event summaries contextual rather than causal.

### Stage 5B — mock observation adapter

File: `src/observation_adapter.py`

Validates synthetic observation batches and separates successful raw balances from read errors. Missing configured pools become explicit errors. A failed read is never interpreted as a zero balance.

### Stage 5C — alert contract

File: `src/alert_contract.py`

Defines and validates alert intent, delivery attempt, and delivery result records. It does not send notifications or schedule retries.

### Stage 5D / 5H — versioned state snapshots

File: `src/state_store.py`

Provides JSON-compatible in-memory serialization/restoration. Schema v2 includes `last_observed_at`; v1 snapshots remain readable and migrate with unknown observation time. This is not a database or durable storage layer.

### Stage 5E — offline orchestration

File: `src/offline_orchestrator.py`

Coordinates validated observations, the existing monitoring engine, explicit mock delivery outcomes, alert records, and state snapshots. It does not perform I/O.

### Stages 5F–5L — audits and hardening

- 5F: static integration audit recorded zero-balance, duplicate block, configuration, timestamp, retry, and state-integrity risks.
- 5G: defined conservative policy decisions and strengthened orchestration validation.
- 5H: state schema v2, v1 migration, state/config compatibility, and timestamp continuity.
- 5I: recovery/replay tests for restored continuation, duplicate block rejection, deterministic IDs, and caller-state immutability.
- 5J: read-only consistency audit identified alert-ID ambiguity, event-summary validation, and iterable-shape gaps.
- 5K: resolved those three findings with canonical structured alert-ID encoding and stricter boundary validation.
- 5L: read-only integration-readiness review. Conclusion: external integration is not approved yet.

### Stage 5M — chain identity and observation schema

File: `src/chain_identity.py`

Adds a provider-neutral typed schema for chain identity, block number/hash/parent hash, pool and token contract identity, protocol/factory identity, metric units/scale, configuration version, source provenance, and raw integer observations. Base can be represented as `eip155:8453`, but the schema is not Base-only.

It is still mock-only and does not fetch chain data.

## 5. What has been tested

Before Stage 5M, the user reported local acceptance of Stage 5K:

- `python -m pytest -q`: 135 passed
- `python -m py_compile src/*.py tests/*.py`: passed

Stage 5L was a read-only review. Stage 5M adds new schema tests; its final test count and acceptance must be updated after the user pulls the commit and runs the commands. Do not report the Stage 5M suite as passed until that result is available.

## 6. Current limitations and design decisions

- No Base RPC or indexer connection.
- No Aerodrome factory/pool deployment verification.
- No live wallet tracking or wallet attribution.
- No swap-event decoding or rolling volume calculation.
- No real-time Telegram/Discord alerts.
- No database or durable checkpointing.
- No outbox, retry scheduler, or provider-side idempotency.
- No finality/reorg handling yet.
- No production deployment or monitoring.
- No wallet, signer, transaction, approval, or funds movement functionality.

Important behavior still requiring an explicit product decision: a zero-to-positive balance transition establishes a new baseline rather than generating a normal relative-change alert. Failed delivery does not create an automatic retry. These semantics are documented and should not be silently changed.

## 7. What remains before any live read-only integration

The staged plan is:

- **5N — chain consistency and reorg simulation:** define canonical block progression, parent linkage, confirmation/finality policy, rollback/replay behavior, and tests using synthetic forks.
- **5O — durable state and alert outbox design:** select atomic checkpoint semantics, crash recovery, schema migration, and explicit retry/idempotency policy. Design first; mock implementation only until accepted.
- **5P — provider adapter contract and failure simulation:** define provider-neutral read interfaces, typed errors, timeouts, limits, rate limiting, and fake-provider tests. No real RPC.
- **5Q — observability and operational threat model:** structured logs/metrics, health signals, redaction, dry-run defaults, allowlists, resource ceilings, and operational runbooks.
- **Final offline review:** full regression, architecture trace, docs, limitations, and acceptance record.

Only after a separate explicit readiness review should a narrowly scoped read-only staging adapter be considered. It should not have wallet or transaction capabilities.

## 8. Questions where Lauki's original context would be valuable

Please help clarify the intended product requirements—not assume the current simulator already implements them:

1. For whale tracking, is the target behavior pool-level liquidity/balance changes, large swaps, wallet-level trade attribution, or a combination?
2. For volume tracking, should volume mean raw swap volume per pool, token-denominated volume, USD-normalized volume, or several clearly separated metrics?
3. Which Aerodrome pool types and versions should be in scope (for example, volatile/stable pools or specific deployments)? Confirm against authoritative deployment documentation rather than guessing addresses.
4. What should count as a whale: a fixed notional threshold, a pool-relative threshold, a percentile, or a configurable rule?
5. What time windows matter: per block, 5-minute, hourly, daily, or configurable?
6. Which output is desired: research dashboard, alert feed, API, or a combination?
7. What authoritative data source and historical coverage are appropriate for Base, and what are its rate limits/costs?
8. How should reorgs, duplicate events, missing logs, and provider disagreement affect published metrics?

## 9. Suggested next collaboration

Lauki can review this brief and help refine the target analytics model while the repository continues through offline correctness stages. The most useful next input is a concrete event/metric specification: exact definitions for whale activity, volume, pool identity, time windows, and alert criteria.

The key architectural principle is to keep **chain data acquisition, metric interpretation, monitoring decisions, persistence, and alert delivery as separate components**. This makes the system auditable and allows mock tests to remain deterministic before any external integration is considered.
