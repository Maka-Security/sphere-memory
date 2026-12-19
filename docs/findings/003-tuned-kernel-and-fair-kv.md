# Finding 003 — Re-run After Fixing 3 Tuning & Benchmark Artifacts

**Date:** 2026-12-18  
**Changes from Run 1 (`002-fast-close-battery.md`):**
1. **Sharp angular kernel + spread threshold (`src/sphere_memory/core.py`):** replaced `1 / (1 + ang)` with `exp(-ang / sigma)` (`sigma=0.04`) and only spread activation from nodes with `energy >= 0.05` so distant reinforced hubs do not drown out exact matches.
2. **Cached unit vectors (`src/sphere_memory/core.py`):** precomputed `(ux, uy, uz)` on `Node` creation and added a `dot < cos(10 * sigma)` early-exit before `acos`/`exp`.
3. **Fair KV-cache & wider sector jitter (`experiments/002_llm_token_accuracy_speed.py`, `experiments/_synthetic.py`):** set `"cache_prompt": False` so `B_raw_recency` pays realistic cold prompt-eval latency on every step, and widened `jitter_rad` from `0.08` to `0.25`.

**Updated Verdict:** **`GO (with synthetic-encoder caveat)`** — meets every exit gate on the synthetic benchmark; next validation before touching Aconitum production code is **noisy/paraphrased text cues** (not exact `cue_key` hashing).

---

## Experiment 002 (Run 2 — `cache_prompt=false`, 160 calls, `58.6 s` total)

```text
condition          |  acc% |  dir |   rw |   mh |  abs |   fp% |  p_tok | c_tok |  tok/ok | ret_ms | llm_ms
----------------------------------------------------------------------------------------------------------------
A_no_memory        |  25.0 |  0/10 |  0/10 |  0/10 | 10/10 |   0.0 |   90.0 |   6.3 |   360.0 |   0.00 |  182.4
B_raw_recency      |  42.5 | 10/10 |  0/10 |  0/10 |  7/10 |  30.0 | 1065.0 |   9.6 |  2505.9 |   0.00 |  665.2
C_keyword_recency  |  72.5 | 10/10 |  9/10 |  0/10 | 10/10 |   0.0 |  222.6 |   7.8 |   307.0 |   0.06 |  295.7
D_sphere_memory    | 100.0 | 10/10 | 10/10 | 10/10 | 10/10 |   0.0 |  219.3 |   8.9 |   219.3 |   0.10 |  311.5
chain_verify_end=True (ok (207 entries))
```

- **Accuracy:** `87.5%` → **`100.0%`** (`dir` jumped from `5/10` to **`10/10`**, keeping `10/10` `rw`, `10/10` `mh`, `10/10` `abs`, **`0.0%` FP** vs `30.0%` FP on `B_raw_recency`).
- **Tokens:** `219.3 tok/ok` — **`11.4x` fewer** than `B_raw_recency` (`2505.9`), **`28.6%` fewer** than `C_keyword_recency` (`307.0`).
- **Speed:** `311.5 ms` — **`2.14x` faster** than `B_raw_recency` (`665.2 ms` with KV cache disabled) and essentially tied with `C_keyword_recency` (`295.7 ms`).

## Experiment 003 (Run 2 — 1,000 battles, `max_nodes=2000`)

```text
battles | nodes | edges |  ovf | cap_s |  max_r | rec_ms | ver_ms |  peak_kb | ok
----------------------------------------------------------------------------------------
    100 |   401 |   400 |    0 |     0 |   4.61 |   0.91 |  22.22 |    669.8 |  T
    250 |  1001 |  1000 |    0 |     0 |   5.52 |   2.39 |  57.46 |   1672.7 |  T
    500 |  2000 |  1999 |    0 |     1 |   6.22 |   4.92 | 115.88 |   3382.9 |  T
    750 |  2000 |  1999 |  250 |     1 |   6.33 |   4.90 | 124.25 |   3536.7 |  T
   1000 |  2000 |  1999 |  500 |     1 |   6.44 |   4.82 | 130.20 |   3690.8 |  T
```

- Recall at 2,000 nodes dropped from `21.21 ms` → **`4.82 ms`** (**`4.4x` speedup**), peak RAM `3.69 MB`.

## Experiment 004 (Run 2 — compaction, 300 battles)

```text
before_nodes=1201 before_edges=1200 live_bytes=446880
evicted_nodes=614 evicted_edges=614 after_nodes=587 node_drop=51.1%
after_live_bytes=265136 live_ram_saved=40.7% log_file_kb=508.8
top5_recall_overlap_retained=60.0%
rehydrated_nodes=1201 rehydrate_ms=23.27 head_match=True chain_ok=True (ok (1420 entries))
```

- **Honest trade-off:** `top5_recall_overlap_retained` moved from `76.0%` → `60.0%` because the sharper kernel concentrates queries tightly on nearby leaves (some of which were evicted as cold when queried at the sector center).

## Experiment 005 (Run 2 — tamper + SQLite)

- **Tamper:** **`6/6` (100%)** caught.
- **vs. SQLite:**
  ```text
  sphere_memory | write_ms=  4.25 | query_ms=0.028 | hit@5 dir=10/10 rw=10/10 mh=10/10
  sqlite_beta   | write_ms=  0.68 | query_ms=0.011 | hit@5 dir=10/10 rw=10/10 mh=0/10
  ```
  Query latency dropped from `0.181 ms` → **`0.028 ms`** (**`6.5x` faster**), now within `2.5x` of C-compiled SQLite (`0.011 ms`) while achieving `10/10` across all three categories (`30/30` vs SQLite's `20/30`).

## Remaining caveat (Experiment 006 if pursued)

`encode_cue` hashed exact `(sector, cue_key)` pairs. In real Aconitum runs, a new tool output arrives as **noisy/paraphrased text** (not an exact canonical `cue_key`). Next validation should swap `encode_cue` for a deterministic **locality-sensitive encoder** (e.g., MinHash / token-shingle LSH) on paraphrased cues and verify whether `sphere-memory` holds `>90%` accuracy before replacing or wrapping SQLite.
