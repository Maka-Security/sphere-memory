# Design — Experiment 007 MITRE Encoder Gate + Live Sphere Monitor

**Date:** 2026-12-19  
**Repo:** `/mnt/seagate/maka/projects/PycharmProjects/sphere-memory`  
**Status:** Approved; implementation plan at `docs/superpowers/plans/2026-12-19-mitre-encoder-live-monitor.md`  
**Prior verdict:** Pillar 1 remains `CLOSED — GO FOR HYBRID`. This is a follow-on gate, not an Aconitum runtime change.  
**Framework:** system-design plugin — Requirements, High-Level Design, Deep Dive, Scale & Reliability, Trade-off Analysis. Measurement output and tests are first-class contracts, not afterthoughts.

## Goal

Measure whether a public MITRE ATT&CK coordinate encoder, with Experiment 006 hybrid token/MinHash fallback, can lift paraphrase recall from `45.7%` / `46.7%` to at least `80%` while keeping false positives at `0%`. Ship a stdlib-only live monitor so sphere growth can be watched while the lab runs.

## Out of scope

- Wiring sphere memory into Aconitum `nervous/` or `investigation/`.
- Accepting ADR-022.
- Dense embeddings, npm, or a vector database.
- Compaction-overlap recovery and failure/`pull` weakening (later gates).

---

## 1. Requirements

### Functional requirements

- Encode public ATT&CK tactics as `theta_urad` and technique IDs as `phi_urad`.
- Map stored banners and queries independently with a deterministic, offline `map_text()`.
- Run Experiment 007 on the same 50 Experiment 006 templates + 10 negatives.
- Score exact target-node `hit@5`. Direct target is parent `B{idx}`. Multi-hop target is the linked finding child.
- Fall back to Experiment 006 hybrid token/MinHash when a query does not map.
- For multi-hop, 1-hop spreading from a mapped parent may retrieve the finding child. Child payloads such as `winning_tool=...` are not required to map to ATT&CK.
- Serve a live monitor on loopback that shows expansion from `r = 0`, `REINFORCE` pull, splits, and links.
- Persist measured stdout, including failures, under `docs/findings/`.

### Non-functional requirements (measurement gates)

These are the numbers the experiment and tests must report. Do not retune a gate after seeing results.

| Gate | Metric | Pass |
|------|--------|------|
| G1 paraphrase | `8_mitre_plus_hybrid` `para%` | `>= 80.0` |
| G2 multi-hop paraphrase | `8_mitre_plus_hybrid` `mh_p%` | `>= 80.0` |
| G3 false positives | `fp%` on 10 negatives | `== 0.0` |
| G4 mild non-regression | `mild%` and `mh_m%` | `== 100.0` (Experiment 006 hybrid) |
| G5 chain | `verify_chain()` | `ok` |
| G6 encoder determinism | same technique → same `(theta_urad, phi_urad)` | pytest |
| G7 unmapped honesty | unknown / reverse-only text | `map_text()` returns `None`; no invented IDs |
| G8 monitor bind | host | `127.0.0.1` only; non-loopback bind refused |
| G9 monitor snapshot | JSON fields | `t_now`, `max_r`, node/edge counts, chain status, per-node `id/theta/phi/r/pull/kind/depth` |
| G10 latency (observe) | mean query `q_ms` | record; no pass/fail unless `> 25 ms` at this corpus size |

Coverage is reported, not gated: `mapped%` for stored banners, mild queries, and paraphrase queries, split by direct vs multi-hop vs negatives.

### Constraints

- Python 3.11+ standard library only in `src/sphere_memory/` and the monitor.
- Do not import `redworkflow` / Aconitum packages or customer data.
- Synthetic or public-domain data only. ATT&CK table is a copied public crosswalk, not a live MITRE download at experiment time.
- Hard `max_nodes` / `max_depth` caps.
- Immutable birth coordinates; learning appends hash-chained deltas.
- Monitor never binds `0.0.0.0`.

---

## 2. High-Level Design

### Components

```text
+----------------------+     +---------------------------+
| public ATT&CK table  | --> | attack_coords.py          |
| tactics + techniques |     | map_text / coords_for     |
+----------------------+     +-------------+-------------+
                                           |
                                           v
+----------------------+     +---------------------------+
| Exp 006 templates    | --> | 007_mitre_paraphrase_     |
| + hybrid helpers     |     | encoder.py                |
+----------------------+     | methods 4,5,6,7,8         |
                             +------+-------------+------+
                                    |             |
                         measured   |             | optional
                         stdout     v             v
                             +-------------+  +------------------+
                             | findings/   |  | var/007-sphere   |
                             | 005-...md   |  | .jsonl replay    |
                             +-------------+  +--------+---------+
                                                       |
                                                       v
                             +-----------------------------------+
                             | monitor (127.0.0.1:8765)          |
                             | snapshot JSON + canvas growth     |
                             +-----------------------------------+
```

### Data flow

1. **Encode:** stored text / query → `map_text()` → technique ID or `None` → `coords_for()` or hybrid fallback.
2. **Write:** Experiment 007 builds capped spheres, records birth events on the hash chain, optionally `save_log("var/007-sphere.jsonl")`.
3. **Measure:** each method answers mild / paraphrase / multi-hop / negative queries; harness prints one comparison table plus a coverage block.
4. **Observe:** monitor loads a log or grows a demo sphere and publishes snapshots; it does not change Experiment 007 scores.
5. **Record:** copy the exact printed table into `docs/findings/005-mitre-paraphrase-encoder.md` and `FINDINGS.md`.

### API contracts

`attack_coords.py`:

- `map_text(text: str) -> AttackHit | None`
- `coords_for(technique_id: str) -> tuple[int, int]`
- `AttackHit`: `technique_id`, `tactic_id`, `theta_urad`, `phi_urad`

Monitor:

- `GET /` HTML canvas
- `GET /snapshot` JSON matching gate G9
- CLI `--host` default `127.0.0.1`; any other host exits non-zero
- CLI `--log PATH` replays JSONL; omitted log runs a capped demo

### Storage

- Runtime engine state stays in `SphereMemory`.
- Optional experiment log: `var/007-sphere.jsonl` (gitignored if a `var/` ignore is added; otherwise write under `/tmp` or a gitignored path).
- Durable record: findings markdown, not the monitor.

---

## 3. Deep Dive

### Data model

- `TACTICS`: 14 Enterprise tactics in kill-chain order, evenly spaced on `theta`.
- `TECHNIQUES`: small public table of IDs actually used by this gate; each has one primary tactic and stable `phi`.
- Sphere nodes keep existing birth fields. Technique ID may be stored only in the experiment harness side tables, not by mutating `core.py` birth hashes unless a later ADR requires it.
- Reverse templates with no honest Enterprise technique stay unmapped.

### Measurement output contract

Experiment 007 stdout must contain, in order:

1. Header naming corpus size (`35` direct, `15` multi-hop, `10` negatives) and scoring rule (`exact target node hit@5`).
2. Comparison table with columns: `method`, `mild%`, `para%`, `mh_m%`, `mh_p%`, `abs_ok`, `fp%`, `q_ms`.
3. MITRE coverage block: `mapped_stored`, `mapped_mild`, `mapped_para`, `unmapped_para` counts, plus the list of unmapped paraphrase strings.
4. Gate block: `G1`–`G5` each printed as `PASS` or `FAIL` with the measured value.
5. `chain_ok=True/False`.
6. Verdict line: `EXPERIMENT_007 PASS` only if G1–G5 all pass; otherwise `EXPERIMENT_007 FAIL`.

The finding file quotes this stdout verbatim. Narrative comes after the raw table.

### Scoring rules

- A method hit requires the exact target node ID in the top 5.
- Tool-name presence is not a hit.
- Negative false positive: any returned node that carries a winning tool.
- `7_mitre_only` abstains on unmapped queries; that counts as a miss on positives and as correct abstention on negatives if no tool-bearing node is returned.
- `8_mitre_plus_hybrid` uses MITRE when the **query** maps; otherwise Experiment 006 hybrid token overlap + 1-hop spread.

### Error handling

- Unknown technique ID in `coords_for` raises `KeyError`.
- `map_text` never raises on ordinary strings; empty/unknown returns `None`.
- Monitor `load_log` failure returns HTTP 500 with the chain error; it does not draw a partial tampered sphere as healthy.
- Non-loopback bind exits before `serve_forever`.

### Tests (assist measurement; do not replace it)

Pytest proves contracts. The 80% gate is measured by the experiment script, not asserted as a flaky unit test.

| Test | Asserts | Gate |
|------|---------|------|
| `test_attack_coords_stable` | same technique always same urad pair; different tactics differ in theta | G6 |
| `test_map_text_unknown_none` | nonsense and a reverse-only phrase return `None` | G7 |
| `test_map_text_paraphrase_pair` | at least one known zero-overlap pair from Exp 006 maps to the same technique (for example syn-sweep vs wide-range port discovery → `T1595.001` or `T1046`) | encoder sanity |
| `test_monitor_snapshot_shape` | snapshot has G9 fields; `r` is computed, not stored | G9 |
| `test_monitor_rejects_nonlocal_bind` | host `0.0.0.0` is refused | G8 |
| existing core tests | genesis, caps, compact, sharp kernel, tamper | G5 regression |

Experiment 007 remains the measurement instrument for G1–G4 and G10.

---

## 4. Scale and Reliability

- Corpus is small (`110` queries). Latency is observational; correctness gates dominate.
- Sphere caps stay at Experiment 006 values: `max_nodes=2000`, `max_depth=3`.
- Monitor demo is capped (`max_nodes <= 200`) so the canvas stays readable.
- Single-writer, local process. No multi-host monitor.
- Reliability checks: chain verify after the experiment; monitor refuses tampered logs; bind stays loopback.
- Revisit if the ATT&CK table grows past this gate, or if monitor snapshots exceed a few hundred nodes without clustering.

---

## 5. Trade-off Analysis

| Decision | Choice | Trade-off |
|----------|--------|-----------|
| Encoder | Public ATT&CK + hybrid fallback | Paraphrase can jump if mapping works; coverage holes fall back to the 46% token ceiling |
| MITRE-only | Measured, not primary | Honest coverage, likely fails G1/G2 if reverse/IoT queries do not map |
| Scoring | Exact target node `hit@5` | Avoids Experiment 006's first tool-collision inflation |
| Gate | 80% / 0% FP, no retune | A near-miss is recorded as FAIL |
| Tests | Contracts in pytest; scores in the experiment | Prevents baking a hoped-for 80% into unit tests |
| Monitor | stdlib loopback canvas | Live growth visible; not a production Aconitum UI |
| Lab isolation | Copy public table; no Aconitum import | Mapping may differ slightly from `investigation/mitre.py` until a later sync |

**Rejected:** dense embeddings; inventing ATT&CK IDs for reverse templates; scoring by tool name; binding the monitor on all interfaces; updating Aconitum runtime in this pass.

**Revisit later:** compaction overlap, failure/`pull` weakening, spatial index above 5k nodes, syncing the lab table with `investigation/mitre.py` if ADR-022 is accepted.

---

## Docs after the measured run

- `docs/findings/005-mitre-paraphrase-encoder.md` with verbatim stdout and gate verdict.
- `FINDINGS.md` index row `008`.
- Update `docs/SYSTEM_DESIGN.md` with a new measured addendum using this same 5-part framework.
- Update `README.md` / `docs/RESEARCH_PILLARS.md` only with measured results.

## Success

The lab pass is complete when Experiment 007 prints the measurement contract, G1–G5 are explicitly PASS or FAIL, pytest covers G6–G9, findings quote the raw table, `docs/SYSTEM_DESIGN.md` records the measured addendum, and the live monitor shows a growing sphere on `127.0.0.1`.
