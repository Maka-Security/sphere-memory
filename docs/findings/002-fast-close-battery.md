# Finding 002 — 4-Experiment Fast-Close Battery (`002`–`005`)

**Date:** 2026-12-18 *(historical Run 1 record — superseded by Run 2 in [003-tuned-kernel-and-fair-kv.md](003-tuned-kernel-and-fair-kv.md) and closed in [004-noisy-text-last-gate.md](004-noisy-text-last-gate.md))*  
**Verdict:** **`PARTIAL`** — keep SQLite for exact lookups; borrow 1-hop spreading activation, outcome `pull`, and hash-chained delta logging as a hybrid layer. Do **not** replace SQLite with pure geometric recall.

---

## Experiment 002 — Live LLM tokens, accuracy, and speed

- **Endpoint:** Hermes 3 8B on `http://127.0.0.1:8093/v1/chat/completions` (`temperature=0.0`, `max_tokens=32`, strict JSON enum schema, 1 warm-up call + 160 measured calls, total wall time `37.5 s`).
- **Dataset:** `seed=42`, 100 synthetic battles, 40 questions (`10` direct recent, `10` reinforced-winner vs. 3 newer failing decoys, `10` multi-hop parent→child link, `10` abstention expecting `"unknown"`).

```text
condition          |  acc% |  dir |   rw |   mh |  abs |   fp% |  p_tok | c_tok |  tok/ok | ret_ms | llm_ms
----------------------------------------------------------------------------------------------------------------
A_no_memory        |  25.0 |  0/10 |  0/10 |  0/10 | 10/10 |   0.0 |   90.0 |   6.3 |   360.0 |   0.00 |  164.2
B_raw_recency      |  47.5 | 10/10 |  0/10 |  0/10 |  9/10 |  10.0 | 1065.0 |   8.7 |  2242.1 |   0.00 |  230.8
C_keyword_recency  |  75.0 | 10/10 | 10/10 |  0/10 | 10/10 |   0.0 |  222.6 |   7.8 |   296.8 |   0.06 |  269.1
D_sphere_memory    |  87.5 |  5/10 | 10/10 | 10/10 | 10/10 |   0.0 |  218.9 |   8.3 |   250.2 |   0.27 |  263.7
chain_verify_end=True (ok (207 entries))
```

### What 002 showed (wins and losses)
- **Win — overall accuracy & multi-hop:** `D_sphere_memory` scored **`87.5%`** vs. `75.0%` (`C_keyword_recency`) and `47.5%` (`B_raw_recency`), solving **`10/10` multi-hop** where both baselines scored **`0/10`**, with **`0.0%` false positives** on abstention.
- **Win — token efficiency:** `D_sphere_memory` used **`218.9` prompt tokens** (`79.4%` fewer than `B_raw_recency`'s `1065.0`) and **`250.2` prompt tokens per correct answer** (**`8.96x` better** than raw recency's `2242.1`, **`15.7%` better** than keyword's `296.8`).
- **Loss — direct recent exact-cue recall (`5/10` vs. `10/10`):** heavily reinforced older `rw`/`mh` nodes in the same sector (`pull=5.0` and `1.5`) crowded out brand-new unreinforced `direct` nodes in `top_k=5`. Pure angular proximity + `pull` needs an exact-key merge (or higher recency floor) to match keyword search on exact direct lookups.
- **Nuance — wall-clock speed (`263.7 ms` vs. `230.8 ms`):** `D_sphere_memory` was slightly faster than `C_keyword_recency` (`263.7` vs `269.1 ms`), but slightly slower than `B_raw_recency` (`230.8 ms`) because `B` repeated the exact same 2,800-char prefix across all 40 calls and hit `llama.cpp`'s KV prefix cache, whereas `D` changed its 5 recalled lines on every query.

---

## Experiment 003 — Scale & cap stress test (1,000 battles, CPU)

```text
battles | nodes | edges |  ovf | cap_s |  max_r | rec_ms | ver_ms |  peak_kb | ok
----------------------------------------------------------------------------------------
    100 |   401 |   400 |    0 |     0 |   4.61 |   3.86 |  22.38 |    717.6 |  T
    250 |  1001 |  1000 |    0 |     0 |   5.52 |  11.42 |  58.07 |   1780.9 |  T
    500 |  2000 |  1999 |    0 |     1 |   6.22 |  22.09 | 117.83 |   3600.8 |  T
    750 |  2000 |  1999 |  250 |     1 |   6.33 |  21.32 | 120.62 |   3754.8 |  T
   1000 |  2000 |  1999 |  500 |     1 |   6.44 |  21.21 | 133.08 |   3908.8 |  T
```

- **Result: PASS.** Cap held cleanly at `2000` nodes / `1999` edges (`500` `OverflowError`s caught gracefully, zero crash), recall stayed at **`21.21 ms`** (under the `25 ms` gate), `max_r = 6.44`, peak `tracemalloc` = **`3.91 MB`**, `ok = T`.

---

## Experiment 004 — Outer-rim compaction & replay (300 battles, CPU)

```text
before_nodes=1201 before_edges=1200 live_bytes=418056
evicted_nodes=614 evicted_edges=614 after_nodes=587 node_drop=51.1%
after_live_bytes=251048 live_ram_saved=39.9% log_file_kb=508.8
top5_recall_overlap_retained=76.0%
rehydrated_nodes=1201 rehydrate_ms=21.73 head_match=True chain_ok=True (ok (1420 entries))
```

- **Result: PASS.** Evicted **`51.1%`** of live nodes (`39.9%` live RAM saved), retained **`76.0%`** top-5 recall overlap, and re-hydrated all `1,201` nodes losslessly in **`21.73 ms`** with exact `head_match=True` and `chain_ok=True`.

---

## Experiment 005 — Tamper detection & SQLite baseline (CPU)

```text
=== PART A: TAMPER DETECTION (6 corruptions) ===
  flip_theta_urad       : CAUGHT (tampered entry_hash at seq 1)
  alter_payload_hash    : CAUGHT (tampered entry_hash at seq 1)
  alter_tick            : CAUGHT (tampered entry_hash at seq 2)
  alter_reinforce_delta : CAUGHT (tampered entry_hash at seq 2)
  delete_middle_line    : CAUGHT (corrupt chain link at seq 103)
  swap_adjacent_lines   : CAUGHT (corrupt chain link at seq 3)
tamper_caught=6/6

=== PART B: SPHERE-MEMORY VS SQLITE BETA-BINOMIAL (100 battles, 40 queries) ===
sphere_memory | write_ms=  4.22 | query_ms=0.181 | hit@5 dir=6/10 rw=10/10 mh=10/10
sqlite_beta   | write_ms=  0.70 | query_ms=0.011 | hit@5 dir=10/10 rw=10/10 mh=0/10
```

- **Result:** **`6/6` (100%)** tamper detection passed. SQLite is **`~6x` faster** on writes and **`~16x` faster** on queries with **`10/10`** direct + **`10/10`** reinforced, while `sphere-memory` wins multi-hop (**`10/10` vs. `0/10`**).

---

## Final Gate Verdict: `PARTIAL`

Keep Aconitum's SQLite store as the exact-lookup engine (and safety-gate source), and if integrating into Aconitum later, adopt a **hybrid** combining:
1. SQLite exact-key / Beta-Binomial lookup (preserves `10/10` direct recall and `0.011 ms` speed).
2. Explicit transition/parent-child edges with 1-hop spreading activation + outcome `pull` (adds `10/10` multi-hop recall and `8.96x` better `tok/ok` vs. raw dumps).
3. Append-only SHA-256 hash-chained log for tamper-evident battle replay.
