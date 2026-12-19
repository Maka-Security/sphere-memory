# Finding 005 — Experiment 007: MITRE ATT&CK Paraphrase Encoder Gate

**Date:** 2026-12-19  
**Script:** `experiments/007_mitre_paraphrase_encoder.py` (same 50 templates + 10 negatives as Experiment 006; MITRE spawn angles + `8_mitre_plus_hybrid` recall).  
**Scoring:** exact target node `hit@5`; gates G1–G5 on method `8_mitre_plus_hybrid` only.

## Measured output

```text
corpus=35 direct + 15 multi-hop + 10 negatives
scoring=exact target node hit@5
method               | mild% | para% | mh_m% | mh_p% | abs_ok |   fp% |  q_ms
------------------------------------------------------------------------------
4_hybrid_tok_sphere  | 100.0 |  45.7 | 100.0 |  46.7 | 10/10  |   0.0 | 0.013
7_mitre_only         |  60.0 |  17.1 |  13.3 |   0.0 | 10/10  |   0.0 | 0.010
8_mitre_plus_hybrid  |  88.6 |  42.9 | 100.0 |  46.7 | 10/10  |   0.0 | 0.278
5_keyword_recency    | 100.0 |  45.7 |   0.0 |   0.0 | 10/10  |   0.0 | 0.020
6_sqlite_exact       |   0.0 |   0.0 |   0.0 |   0.0 | 10/10  |   0.0 | 0.007
mapped_stored=32/50 mapped_mild=27/50 mapped_para=10/50 unmapped_para=40
G1 para%=42.9 FAIL
G2 mh_p%=46.7 FAIL
G3 fp%=0.0 PASS
G4 mild%=88.6 mh_m%=100.0 FAIL
G5 chain=PASS (ok (81 entries))
G10 q_ms=0.278 OBSERVE
chain_ok=True
EXPERIMENT_007 FAIL
```

(Full `unmapped_para:` list is in `/tmp/exp007.out` and experiment stdout; 40 of 50 paraphrase queries did not match any `_RULES` phrase.)

## Conclusions

1. **80% paraphrase gate not met.** `8_mitre_plus_hybrid` scored **`42.9%` direct paraphrase** and **`46.7%` multi-hop paraphrase** — essentially the same ceiling as Exp 006 hybrid tokens (`45.7` / `46.7`), not **`≥80%`**.
2. **Coverage bottleneck, not sphere geometry.** Only **`10/50`** paraphrase queries map via `map_text`; **`40/50`** fall through to token hybrid on the query. MITRE coordinates help when the **paraphrase wording** still hits phrase rules; synonym-heavy paraphrases do not.
3. **`7_mitre_only` is insufficient alone** (`17.1%` para, `0%` mh_p): many techniques share one ID, and multi-hop targets need token ranking inside the technique set — but unmapped queries abstain entirely.
4. **Mild regression on hybrid path.** `8_mitre_plus_hybrid` dropped mild direct recall to **`88.6%`** (vs `100%` for pure hybrid) when MITRE query mapping selects the wrong sibling node under the same technique bucket.
5. **Safety preserved.** **`0%` FP** on negatives (G3) and **hash chain OK** (G5). Latency **`0.278 ms`** per query (G10 observe).

## Verdict

**`EXPERIMENT_007 FAIL`** — the copied public phrase table is too sparse to lift paraphrase recall; reaching **80%** on this corpus requires richer query-time normalization (more rules, structured tags, or embeddings), not spawn-angle changes alone.