# Finding 001 — Expansion vs. Fracture Benchmark (100 Synthetic Battles)

**Date:** 2026-12-18  
**Script:** `experiments/001_expansion_vs_fracture.py` (`seed=42`, `battles=100`, `radial_step=0.25`, `max_nodes=2000`, `max_depth=3`)  
**Runtime:** Python 3.13.5, stdlib-only (`PYTHONPATH=src python3 experiments/001_expansion_vs_fracture.py`)

## Measured output

```text
config                 | nodes | edges | assoc | avg_a |  iso% | avg_t |  max_r | rec_ms | ver_ms | peak_kb | ok
----------------------------------------------------------------------------------------------------------------
linear | euclidean     |   519 |   519 |     1 |  0.02 |  98.0 |  4.16 | 129.25 |  4.870 |  31.90 |  1006.7 |  T
linear | angular+chain |   519 |  1109 |   591 | 11.82 |   1.0 | 15.96 | 129.25 |  5.252 |  54.15 |  1389.4 |  T
log    | euclidean     |   519 |   946 |   428 |  8.56 |   1.0 | 12.70 |   4.87 |  5.336 |  47.66 |  1214.2 |  T
log    | angular+chain |   519 |  1109 |   591 | 11.82 |   1.0 | 15.96 |   4.87 |  5.386 |  54.15 |  1361.7 |  T
```

**Columns:** `assoc` = cross-battle associative edges (`d <= 1.5` Euclidean or `angle <= 0.35 rad` angular); `avg_a` = mean associative degree per battle node; `iso%` = percentage of battle nodes with zero associative links; `avg_t` = mean total degree (including immutable `chain` edges); `max_r` = maximum battle-node radius at end of run; `rec_ms` = mean latency over 50 `recall(top_k=8)` calls; `ver_ms` = full SHA-256 `verify_chain()` time; `peak_kb` = peak Python `tracemalloc` footprint; `ok` = chain verification passed (`T` = True).

## Key conclusions

1. **H1 confirmed — linear expansion + Euclidean linking suffers heat death:** at 100 battles (`max_r = 129.25`), `linear | euclidean` formed only **1** cross-battle associative link (`98.0%` of battles isolated, `avg_a = 0.02`). Related battles born in the same sector drifted far apart purely because of age.
2. **Both brakes prevent heat death — `log | angular+chain` is cleanest:**
   - Switching to `angular+chain` restored **591** cross-battle links (`1.0%` isolated, `avg_a = 11.82`) because angles stay invariant as `r` grows.
   - Switching to `log` expansion kept `max_r` compressed from **129.25** down to **4.87** (a ~26x compression), keeping outer-rim nodes close enough to pull back into working memory on reinforcement.
3. **H2 confirmed — bounded fracturing stayed well inside caps:** 100 battles across 5 sectors produced **519** total nodes (1 genesis + 100 battles + step/finding sub-particles) — well below `max_nodes=2000` with `max_depth=3` and cue deduplication.
4. **H3 & H4 confirmed — fast recall, tiny RAM, intact chain:** `log | angular+chain` averaged **5.39 ms** per recall, **54.15 ms** to re-verify the entire SHA-256 chain (`ok = True`), and **1.36 MB** peak traced Python memory.

## Next experiment (002)

- Scale to **1,000 battles** (hitting `max_nodes` cap) and measure recall latency + outer-rim coarse-graining / compaction.
- Replace random battle links with **outcome-weighted Beta-Binomial transitions** and compare next-step recall precision against a flat per-tool table.
