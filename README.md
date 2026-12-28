# Aerodrome Stage 4 — Offline Monitoring Simulation

## Purpose

A deterministic, offline simulation of pool-balance monitoring,
alert thresholds, cooldowns and notification delivery outcomes.

## Safety boundary

This project is a local test simulation.

It does not connect to:
- Blockchain RPC endpoints
- Telegram
- Wallets
- Databases
- Railway, Render or Vercel services

No transactions or real notifications are performed.

## Architecture

- `src/monitor_simulator.py`: deterministic monitoring state machine.
- `tests/test_monitor_simulator.py`: regression tests.

## Monitoring behaviour

1. The first valid balance establishes a baseline.
2. Later polls compare the current balance against that baseline.
3. A change meeting the configured threshold may trigger an alert.
4. Successful delivery advances the cooldown timestamp.
5. Failed delivery does not advance the cooldown timestamp.
6. The balance baseline advances even when delivery fails.
7. An unchanged balance does not automatically trigger a retry.

A new threshold-crossing balance change is required for another attempt.

Event summaries are contextual only and do not establish causation.

## Requirements

- Python 3.10 or newer
- pytest

## Run tests

```bash
python -m pytest -q
```
