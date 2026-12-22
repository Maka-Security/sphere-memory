# sphere-memory

[![Maka Security](https://img.shields.io/badge/org-Maka--Security-blue)](https://github.com/Maka-Security)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

Standalone research repository for **egocentric expanding spherical memory** backed by an append-only SHA-256 hash chain.

The engine is **domain-agnostic**: cues live on a sphere, time pushes unreinforced memories outward, and learning appends to a tamper-evident log. This repo uses synthetic **security-themed** benchmarks as one harsh text/noise harness; the same core applies to agents, investigations, robotics episodic maps, or any workflow that needs **associative recall plus auditability**.

**Open publication:** [Maka-Security/sphere-memory](https://github.com/Maka-Security/sphere-memory) — branch [`public`](docs/PUBLIC_BRANCH.md). See [SECURITY.md](SECURITY.md).

- **`r = 0` is now:** the live active core where new cues enter. Older nodes expand outward over awake-time ticks without rewriting stored coordinates.
- **Chain-backed immutability:** every birth, split, link, and reinforcement event is appended to a hash-chained JSONL log (`prev_hash` → `entry_hash`). Learning never mutates historical records; it appends delta events.
- **Bounded fracturing:** nodes split only on distinct information cues and stay strictly capped by `max_depth` and `max_nodes` to prevent runaway RAM exhaustion.

## White papers and theory

| Document | Description |
|----------|-------------|
| [**docs/WHITEPAPER.md**](docs/WHITEPAPER.md) | Project white paper: problem, design, measured claims, and **full credit** to prior theory |
| [**docs/LITERATURE.md**](docs/LITERATURE.md) | Annotated bibliography (hyperbolic growth, GNG, agent episodic memory) |
| [**docs/findings/000-initial-theory-and-risks.md**](docs/findings/000-initial-theory-and-risks.md) | Initial theory, heat-death / fracture risks, and design brakes (pre-benchmark) |
| [**docs/SYSTEM_DESIGN.md**](docs/SYSTEM_DESIGN.md) | Five-part system design grounded in Experiments `001`–`006` |
| [**docs/RESEARCH_PILLARS.md**](docs/RESEARCH_PILLARS.md) | Hypotheses H1–H4, exit criteria, pillar verdict |
| [**FINDINGS.md**](FINDINGS.md) | Index of all benchmark runs (including **failures**) |

## Theoretical foundations (summary)

`sphere-memory` is original **integration and measurement** work by **Maka Security**. It builds on ideas from:

- **Hyperbolic / growing networks** — radial time + angular similarity (Papadopoulos, Krioukov, Kitsak, Boguñá; *Nature* 2012 and related). We invert the usual “oldest at center” picture: **`r = 0` is now**, age expands outward, **`pull`** models renewed attention.
- **Hierarchical embeddings** — Poincaré ball limitations motivate our fixed-point spherical storage (Nickel & Kiela, NeurIPS 2017).
- **Growing Neural Gas** — cue-triggered splitting with caps (Fritzke, NeurIPS 1995).
- **Agent episodic memory & spreading activation** — 1-hop `recall()` spread (cf. AriGraph, SYNAPSE, HyperMem; see [LITERATURE.md](docs/LITERATURE.md)).
- **Append-only hash chains** — tamper-evident replay (Cambium-*inspired* pattern; no Cambium code included).

See [WHITEPAPER.md](docs/WHITEPAPER.md) for links and [NOTICE](NOTICE) for trademark and attribution details.

## Why separate from Aconitum?

This repository is an isolated research sandbox. It does **not** import from or modify Aconitum (`redworkflow`), its SQLite store, or any customer/engagement data. Integration with production systems is out of scope until explicitly proposed via ADR after measured exit criteria.

## Quick start

```bash
# Run tests (stdlib-only core; pytest is a dev dependency)
PYTHONPATH=src pytest -q

# Core expansion / fracture benchmark
PYTHONPATH=src python3 experiments/001_expansion_vs_fracture.py

# Live 3D monitor + 10-scenario visual battery
PYTHONPATH=src python3 -m sphere_memory.sim_lab --host 127.0.0.1 --port 8765
# open http://127.0.0.1:8765/

# MITRE paraphrase gate (measurement only; synthetic corpus)
PYTHONPATH=src python3 experiments/007_mitre_paraphrase_encoder.py
```

## Measured headline (Pillar 1)

**CLOSED — GO FOR HYBRID:** keep log expansion, hash chain, caps, and 1-hop spreading; **seed activation with tokens / MinHash / structured normalizers**, not raw 2-angle text alone. Details in [FINDINGS.md](FINDINGS.md) and [docs/findings/004-noisy-text-last-gate.md](docs/findings/004-noisy-text-last-gate.md).

## Layout

- `src/sphere_memory/` — stdlib-only core (`SphereMemory`, hash-chained JSONL log, recall, compaction).
- `src/sphere_memory/monitor.py` — loopback 3D monitor and timeline scrubber.
- `src/sphere_memory/sim_lab.py` — watchable simulation batteries (`--exp007` for Experiment 007 GUI).
- `src/sphere_memory/attack_coords.py` — offline MITRE ATT&CK® tactic/technique angle table (experiment encoder).
- `experiments/` — reproducible, resource-capped benchmarks on synthetic data.
- `docs/findings/` — verbatim measured results (including failures).

## MITRE ATT&CK®

Technique and tactic IDs in `attack_coords.py` and experiments refer to [MITRE ATT&CK®](https://attack.mitre.org/). See [NOTICE](NOTICE).

## License

This project is licensed under the **Apache License, Version 2.0** — see [LICENSE](LICENSE) and [NOTICE](NOTICE).

Copyright 2026 [Maka Security](https://github.com/Maka-Security) contributors.