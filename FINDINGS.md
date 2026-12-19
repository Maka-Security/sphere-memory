# Findings Log — `sphere-memory`

Master record of tests, benchmarks, and experimental findings for Pillar 1 (*Geometric & Chain-Backed Cognitive Memory*). Detailed write-ups live in `docs/findings/`.

**Current Pillar Verdict (2026-12-18):** **`CLOSED — GO FOR HYBRID`** — all 6 experiments (`001`–`006`) completed. **Adopt** `r = ln(1 + age) - pull`, SHA-256 hash-chained append-only deltas, bounded cue-triggered splits, and 1-hop spreading activation. **Seed activation with sector + token/MinHash overlap** (NOT raw 2-angle SimHash/SHA-256, which scored `80–100%` FP on messy text in Experiment 006). Keep SQLite/content-addressed bytes and deterministic safety gates exact.

## Summary index

| ID | Date | Type | Command | Result | Detail |
|----|------|------|---------|--------|--------|
| `000` | 2026-12-18 | Theory / Baseline | `seed=42` 60s spherical sample | Baseline established (`8` primary, `24` sub, `34` edges) | [000-initial-theory-and-risks.md](docs/findings/000-initial-theory-and-risks.md) |
| `T001` | 2026-12-18 | Unit tests | `PYTHONPATH=src pytest -q` | **4 passed in 0.18s** | [tests/test_sphere_memory.py](tests/test_sphere_memory.py) |
| `001` | 2026-12-18 | Benchmark | `PYTHONPATH=src python3 experiments/001_expansion_vs_fracture.py` | **H1–H4 confirmed** (`98.0%` vs `1.0%` isolation) | [001-expansion-vs-fracture-results.md](docs/findings/001-expansion-vs-fracture-results.md) |
| `002` | 2026-12-18 | Live LLM (Hermes 3) | `PYTHONPATH=src python3 experiments/002_llm_token_accuracy_speed.py` | **`87.5%` acc**, `250.2 tok/ok` (`8.96x` vs raw), **`0%` FP**, weak on direct (`5/10`) | [002-fast-close-battery.md](docs/findings/002-fast-close-battery.md) |
| `003` | 2026-12-18 | Scale / Caps | `PYTHONPATH=src python3 experiments/003_scale_and_caps.py` | **PASS** — `2000` node cap held, `21.21 ms` recall, `3.91 MB` peak | [002-fast-close-battery.md](docs/findings/002-fast-close-battery.md) |
| `004` | 2026-12-18 | Compaction / Replay | `PYTHONPATH=src python3 experiments/004_compaction_and_replay.py` | **PASS** — `51.1%` nodes evicted, `39.9%` RAM saved, `76.0%` overlap, `21.73 ms` replay | [002-fast-close-battery.md](docs/findings/002-fast-close-battery.md) |
| `005` | 2026-12-18 | Tamper + SQLite | `PYTHONPATH=src python3 experiments/005_tamper_and_sqlite.py` | **`6/6` tamper caught**; SQLite 16x faster & `10/10` direct, sphere `10/10` vs `0/10` multi-hop | [002-fast-close-battery.md](docs/findings/002-fast-close-battery.md) |
| `006` | 2026-12-18 | Run 2 (tuned kernel + fair KV) | Re-run `002`–`005` with `exp(-ang/0.04)`, unit vecs, `cache_prompt=false` | **`100.0%` acc**, `219.3 tok/ok` (`11.4x` vs raw), `311.5 ms` (`2.14x` faster), `4.82 ms` @ 2k nodes, `30/30` hit@5 | [003-tuned-kernel-and-fair-kv.md](docs/findings/003-tuned-kernel-and-fair-kv.md) |
| `007` | 2026-12-18 | Last gate: noisy/paraphrased text | `PYTHONPATH=src python3 experiments/006_noisy_text_encoder.py` | Pure 2-angle fails (`80–100%` FP); **`hybrid_tok_sphere` wins (`100%` mild & mh_m, `45.7/46.7%` para, `0%` FP, `0.013 ms`)** | [004-noisy-text-last-gate.md](docs/findings/004-noisy-text-last-gate.md) |
| `008` | 2026-12-19 | Visual simulation battery | `PYTHONPATH=src python3 -m sphere_memory.sim_lab` | **10/10 scenarios completed**; log `max_r=1.447` vs linear `2.750`; reinforce/weaken/compact/recall/MITRE/hyperbolic/geodesic all chain-ok | [006-visual-simulation-battery.md](docs/findings/006-visual-simulation-battery.md) |
| `009` | 2026-12-19 | MITRE paraphrase encoder gate | `PYTHONPATH=src python3 experiments/007_mitre_paraphrase_encoder.py` | **`EXPERIMENT_007 FAIL`** — `8_mitre_plus_hybrid` `42.9%`/`46.7%` para (G1/G2); `mapped_para=10/50`; G3/G5 pass | [005-mitre-paraphrase-encoder.md](docs/findings/005-mitre-paraphrase-encoder.md) |
| `T010` | 2026-12-19 | Regression sweep | `pytest` + visual battery + Exp 007 | **19 passed**; visual **10/10** unchanged; Exp 007 **FAIL** reproduced | [006-visual-simulation-battery.md](docs/findings/006-visual-simulation-battery.md) |

---

## T001–T003 — Core unit tests (2026-12-18)

- **Environment:** Python 3.13.5, stdlib-only (`pytest`).
- **T001:** `4 passed in 0.18s` (genesis, `linear` vs `log` + `reinforce`, cue dedup + caps, `save_log`/`load_log` tamper detection).
- **T002:** `5 passed in 0.03s` (added `test_compact_evicts_cold_leaves_and_rehydrates_from_log`).
- **T003:** `6 passed in 0.02s` (added `test_sharp_kernel_exact_cue_beats_reinforced_neighbor`).

---

## 001 — Expansion vs. fracture benchmark (2026-12-18)

```text
config                 | nodes | edges | assoc | avg_a |  iso% | avg_t |  max_r | rec_ms | ver_ms | peak_kb | ok
----------------------------------------------------------------------------------------------------------------
linear | euclidean     |   519 |   519 |     1 |  0.02 |  98.0 |  4.16 | 129.25 |  4.870 |  31.90 |  1006.7 |  T
linear | angular+chain |   519 |  1109 |   591 | 11.82 |   1.0 | 15.96 | 129.25 |  5.252 |  54.15 |  1389.4 |  T
log    | euclidean     |   519 |   946 |   428 |  8.56 |   1.0 | 12.70 |   4.87 |  5.336 |  47.66 |  1214.2 |  T
log    | angular+chain |   519 |  1109 |   591 | 11.82 |   1.0 | 15.96 |   4.87 |  5.386 |  54.15 |  1361.7 |  T
```

---

## 002 — Live LLM tokens, accuracy, and speed (Hermes 3 8B, 160 calls, 2026-12-18)

```text
condition          |  acc% |  dir |   rw |   mh |  abs |   fp% |  p_tok | c_tok |  tok/ok | ret_ms | llm_ms
----------------------------------------------------------------------------------------------------------------
A_no_memory        |  25.0 |  0/10 |  0/10 |  0/10 | 10/10 |   0.0 |   90.0 |   6.3 |   360.0 |   0.00 |  164.2
B_raw_recency      |  47.5 | 10/10 |  0/10 |  0/10 |  9/10 |  10.0 | 1065.0 |   8.7 |  2242.1 |   0.00 |  230.8
C_keyword_recency  |  75.0 | 10/10 | 10/10 |  0/10 | 10/10 |   0.0 |  222.6 |   7.8 |   296.8 |   0.06 |  269.1
D_sphere_memory    |  87.5 |  5/10 | 10/10 | 10/10 | 10/10 |   0.0 |  218.9 |   8.3 |   250.2 |   0.27 |  263.7
chain_verify_end=True (ok (207 entries))
```

*(Full outputs for `003`–`005` Run 1: [docs/findings/002-fast-close-battery.md](docs/findings/002-fast-close-battery.md); Run 2 tuned kernel + fair KV: [docs/findings/003-tuned-kernel-and-fair-kv.md](docs/findings/003-tuned-kernel-and-fair-kv.md); Experiment 006 noisy/paraphrased last gate: [docs/findings/004-noisy-text-last-gate.md](docs/findings/004-noisy-text-last-gate.md); full architecture: [docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md).)*
