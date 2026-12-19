# Findings Log — `sphere-memory`

Master record of tests, benchmarks, and experimental findings for Pillar 1 (*Geometric & Chain-Backed Cognitive Memory*). Detailed write-ups live in `docs/findings/`.

## Summary index

| ID | Date | Type | Command | Result | Detail |
|----|------|------|---------|--------|--------|
| `000` | 2026-12-18 | Theory / Baseline | `seed=42` 60s spherical sample | Baseline established (`8` primary, `24` sub, `34` edges) | [000-initial-theory-and-risks.md](docs/findings/000-initial-theory-and-risks.md) |
| `T001` | 2026-12-18 | Unit tests | `PYTHONPATH=src pytest -q` | **4 passed in 0.18s** | [tests/test_sphere_memory.py](tests/test_sphere_memory.py) |
| `001` | 2026-12-18 | Benchmark | `PYTHONPATH=src python3 experiments/001_expansion_vs_fracture.py` | **H1–H4 confirmed** (`98.0%` vs `1.0%` isolation) | [001-expansion-vs-fracture-results.md](docs/findings/001-expansion-vs-fracture-results.md) |

---

## T001 — Core unit tests (2026-12-18)

- **Environment:** Python 3.13.5, stdlib-only (`pytest`).
- **Command:** `PYTHONPATH=src pytest -q`
- **Outcome:** `4 passed in 0.18s`
- **Verified behaviors:**
  - `test_genesis_starts_at_origin_and_verifies` — `t_now == 0`, `G0` at `r = 0.0`, SHA-256 chain valid.
  - `test_linear_vs_log_radius_expansion_and_reinforce` — `linear` reaches `100.0`, `log` reaches `ln(101) ≈ 4.615`; `reinforce()` pulls node inward without altering birth `entry_hash`.
  - `test_split_deduplicates_cue_and_respects_caps` — duplicate cues under the same parent return `None`; `max_depth` and `max_nodes` caps halt fracturing (`spawn()` raises `OverflowError` past cap).
  - `test_save_load_roundtrip_and_tamper_detection` — JSONL `save_log`/`load_log` restores exact `head_hash`, `t_now`, and radii; flipping `theta_urad` by `+1` raises `ValueError: tampered entry_hash`.

---

## 001 — Expansion vs. fracture benchmark (2026-12-18)

- **Parameters:** `seed=42`, `battles=100`, `radial_step=0.25`, `max_nodes=2000`, `max_depth=3`, 5 sectors (`recon`, `web`, `auth`, `iot`, `reverse`).
- **Link thresholds:** Euclidean `d <= 1.5`, Angular `angle <= 0.35 rad`.
- **Command:** `PYTHONPATH=src python3 experiments/001_expansion_vs_fracture.py`

```text
config                 | nodes | edges | assoc | avg_a |  iso% | avg_t |  max_r | rec_ms | ver_ms | peak_kb | ok
----------------------------------------------------------------------------------------------------------------
linear | euclidean     |   519 |   519 |     1 |  0.02 |  98.0 |  4.16 | 129.25 |  4.870 |  31.90 |  1006.7 |  T
linear | angular+chain |   519 |  1109 |   591 | 11.82 |   1.0 | 15.96 | 129.25 |  5.252 |  54.15 |  1389.4 |  T
log    | euclidean     |   519 |   946 |   428 |  8.56 |   1.0 | 12.70 |   4.87 |  5.336 |  47.66 |  1214.2 |  T
log    | angular+chain |   519 |  1109 |   591 | 11.82 |   1.0 | 15.96 |   4.87 |  5.386 |  54.15 |  1361.7 |  T
```

### Key findings
1. **Over-expansion ("heat death") confirmed (`H1`):** `linear | euclidean` collapsed to **1** cross-battle link (**`98.0%` isolated**, `avg_a = 0.02`, `max_r = 129.25`).
2. **`log | angular+chain` prevents heat death:** **591** cross-battle links (**`1.0%` isolated**, `avg_a = 11.82`) with `max_r` compressed ~26x from `129.25` to `4.87`.
3. **Bounded fracturing stayed safe (`H2`):** 100 battles produced **519** nodes (well under the `2000` cap) with cue deduplication and `max_depth=3`.
4. **Fast & tamper-evident (`H3`, `H4`):** `log | angular+chain` averaged **5.39 ms** per `recall(top_k=8)`, **54.15 ms** for full SHA-256 `verify_chain()` (`ok = T`), and **1.36 MB** peak traced Python memory.
