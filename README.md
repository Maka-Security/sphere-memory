# sphere-memory

Standalone research repository for **egocentric expanding spherical memory** backed by an append-only SHA-256 hash chain.

- **`r = 0` is now:** the live active core where new cues enter. Older nodes expand outward over awake-time ticks without rewriting stored coordinates.
- **Chain-backed immutability:** every birth, split, link, and reinforcement event is appended to a hash-chained JSONL log (`prev_hash` → `entry_hash`), inspired by Cambium's append-only evidence chain. Learning never mutates historical records; it appends delta events.
- **Bounded fracturing:** nodes split only on distinct information cues and stay strictly capped by `max_depth` and `max_nodes` to prevent runaway RAM exhaustion.

## Why separate from Aconitum?

This repository is an isolated research sandbox. It does **not** import from or modify Aconitum (`redworkflow`), its SQLite store, or any customer/engagement data. Only after hypotheses pass the exit criteria in `docs/RESEARCH_PILLARS.md` will any integration with Aconitum be proposed.

## Quick start

```bash
# Run tests (stdlib-only, requires pytest)
PYTHONPATH=src pytest -q

# Run Experiment 001 (100 synthetic battles, linear vs log, Euclidean vs angular)
PYTHONPATH=src python3 experiments/001_expansion_vs_fracture.py
```

## Layout

- `src/sphere_memory/` — stdlib-only core engine (`SphereMemory`, `Node`, `Edge`, hash-chained JSONL log).
- `experiments/` — reproducible, resource-capped benchmarks on synthetic data.
- `docs/RESEARCH_PILLARS.md` — ongoing research pillar definition, hypotheses, and exit criteria (`CLOSED — GO FOR HYBRID`).
- `docs/SYSTEM_DESIGN.md` — 5-part system design and trade-off analysis grounded in Experiments `001`–`006`.
- `FINDINGS.md` — master index of tests (`T001`–`T003`) and all experiment outcomes (`000`–`006`).
- `docs/LITERATURE.md` — foundational papers and verified outcomes.
- `docs/findings/` — baseline theory and measured benchmark results.
- `tests/` — unit tests covering genesis, chain integrity, tamper detection, caps, and persistence.
