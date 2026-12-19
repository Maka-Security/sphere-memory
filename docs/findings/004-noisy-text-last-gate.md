# Finding 004 — Experiment 006: Noisy & Paraphrased Text Cues (Last Gate)

**Date:** 2026-12-18  
**Script:** `experiments/006_noisy_text_encoder.py` (50 realistic security templates: 35 direct + 15 multi-hop, plus 10 negative controls; 110 queries total; Python 3.13 stdlib-only).  
**Scoring:** **exact target node ID `hit@5`** (direct: `B{idx}`; multi-hop: the linked child `finding` node holding the winning tool) — zero tool-name collision inflation.

## Measured output

```text
method               | mild% | para% | mh_m% | mh_p% | abs_ok |   fp% |  q_ms
------------------------------------------------------------------------------
1_exact_hash_sphere  |  37.1 |  62.9 |  60.0 |  13.3 |  0/10  | 100.0 | 0.018
2_simhash_2d_sphere  |  37.1 |  14.3 |  33.3 |  20.0 |  2/10  |  80.0 | 0.033
3_minhash_sphere     | 100.0 |  40.0 | 100.0 |  40.0 | 10/10  |   0.0 | 0.668
4_hybrid_tok_sphere  | 100.0 |  45.7 | 100.0 |  46.7 | 10/10  |   0.0 | 0.013
5_keyword_recency    | 100.0 |  45.7 |   0.0 |   0.0 | 10/10  |   0.0 | 0.020
6_sqlite_exact       |   0.0 |   0.0 |   0.0 |   0.0 | 10/10  |   0.0 | 0.007
chain_ok=True
```

**Columns:** `mild%` = version drift / reorder on 35 direct items; `para%` = synonym paraphrase on 35 direct items; `mh_m%` = mild query on 15 multi-hop items (tool on linked child); `mh_p%` = paraphrase on 15 multi-hop items; `abs_ok` / `fp%` = 10 unseen negative controls; `q_ms` = mean query latency.

## Final conclusions (closing Pillar 1)

1. **Pure 2-angle text encoding fails on messy text:** both `exact_hash_sphere` (`100.0%` FP) and `simhash_2d_sphere` (`80.0%` FP, `37.1%` mild, `14.3%` para) lose too much signal when compressing arbitrary text into only `(theta, phi)`. **You cannot replace lexical/semantic matching with 2 raw angles alone.**
2. **Sphere structure + lexical seeding is the clear winner (`4_hybrid_tok_sphere` & `3_minhash_sphere`):**
   - `4_hybrid_tok_sphere` (sector + expanded token overlap + 1-hop sphere spreading activation) hits **`100.0%` mild, `100.0%` multi-hop mild, `45.7%` paraphrase, `46.7%` multi-hop paraphrase, `0.0%` FP (`10/10` abstention)** at **`0.013 ms`** — faster than flat `keyword_recency` (`0.020 ms`) and beating it by **+100 points on multi-hop mild** and **+46.7 points on multi-hop paraphrase**.
   - `3_minhash_sphere` matches `100.0%` mild / `100.0%` multi-hop mild / `0.0%` FP (slightly slower at `0.668 ms` due to 64-perm hashing) — directly compatible with Aconitum's existing `brain/near_dup.py` MinHash.
3. **Hard-paraphrase ceiling (`~46%`) without dense embeddings:** stdlib token overlap + a tiny synonym list tops out around `46%` on heavy zero-overlap paraphrases (e.g., `"large /16 subnet tcp syn sweep"` vs `"fast port discovery across wide ip range"`). Reaching `>80%` on heavy paraphrases would require a dense embedding model (or an LLM-extracted normalized tag like Aconitum's `service`/`port`/`attack_type` fields).
4. **SQLite exact lookup (`0.0%`) confirms Aconitum's need for fuzzy/token matching** whenever tool banners drift even by a single version number.

## Final Pillar 1 Verdict: **`CLOSED — GO FOR HYBRID (NOT PURE-GEOMETRY REPLACEMENT)`**

- **Keep:** Aconitum's `r = 0` radial decay (`ln(1 + age) - pull`), **SHA-256 hash-chained append-only log**, **bounded cue-triggered splitting**, and **1-hop spreading activation across linked edges** (the pieces that gave `100%` multi-hop, `6/6` tamper detection, and `11.4x` better `tok/ok`).
- **Use for seeding/addressing:** **sector + token/MinHash overlap** (using Aconitum's existing `brain/near_dup.py` + normalized tags) to seed activation — **not** raw 2-angle SimHash/SHA-256 alone.
- **Keep exact:** SQLite / content-addressed evidence bytes and boolean safety gates (scope, HITL, `verified` status).
