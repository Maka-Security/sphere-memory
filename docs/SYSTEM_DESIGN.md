# System Design — `sphere-memory`

Structured using the 5-part System Design framework (Requirements, High-Level Design, Deep Dive, Scale & Reliability, Trade-off Analysis), grounded in measured results from Experiments `001`–`006` (including Run 2 after kernel/unit-vector tuning, 2026-12-18).

---

## 1. Requirements

### Functional requirements
- Anchor an egocentric memory space at `r = 0` (**now**) where new events enter and older events expand outward over awake-time ticks without rewriting stored coordinates.
- Support hierarchical fracturing (`split()`) triggered strictly by distinct information cues (deduplicated per parent by `payload_hash`).
- Support associative linking (`link()`) and reinforcement (`reinforce()`) that pulls winning nodes inward toward `r = 0`.
- Provide bounded top-K `recall()` combining angular/radial proximity with 1-hop spreading activation.
- Guarantee forensic integrity: every mutation is appended to a SHA-256 hash-chained JSONL log (`verify_chain()`, `save_log()`, `load_log()`).
- Support outer-rim compaction (`compact()`) to drop cold, unreinforced leaf sub-particles from live RAM while preserving full re-hydration from the log.

### Non-functional requirements (measured gates)
- **Recall latency:** `< 25 ms` at `max_nodes=2000` (measured: `4.82 ms` in Experiment 003 Run 2, down from `21.21 ms` in Run 1).
- **Tamper detection:** `100%` detection of coordinate flips, payload hash changes, tick edits, delta edits, deletions, and line swaps (measured: `6/6` in Experiment 005).
- **LLM efficiency:** reduce `prompt_tokens_per_correct_answer` vs. raw recency dump without spiking abstention false positives (measured: `219.3` vs `2505.9 tok/ok` with `cache_prompt=false`, `0.0%` FP, `100.0%` exact-cue accuracy in Experiment 002 Run 2).
- **Footprint:** single-digit MB RAM for thousands of nodes (measured: `3.69 MB` peak `tracemalloc` at 2,000 nodes).

### Constraints
- Python 3.11+ standard library only (`hashlib`, `json`, `math`, `dataclasses`, `pathlib`, `sqlite3`, `urllib.request`). Zero external runtime packages.
- Isolated from Aconitum (`redworkflow`) and customer data; all experiments run on synthetic data only.
- Single-node, local execution (no distributed consensus, no external DB daemon).

---

## 2. High-Level Design

### Component diagram

```text
+-------------------------------------------------------------------+
|                        Caller / Harness                           |
|  (spawn, split, link, reinforce, tick, recall, compact, verify)   |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
|                      SphereMemory (core.py)                       |
|                                                                   |
|  +-------------------------+    +------------------------------+  |
|  | Live In-Memory Graph    |    | Geometry & Recall Engine     |  |
|  | - nodes: id -> Node     |--->| - r = max(0, ln(1+age)-pull) |  |
|  | - edges: (s,d,k)->Edge  |    | - great-circle angle (rad)   |  |
|  | - adj: id -> neighbors  |    | - 1-hop spreading activation |  |
|  +------------+------------+    +------------------------------+  |
|               ^                                                   |
|               | deterministic _apply(entry)                       |
|  +------------+------------+                                      |
|  | Append-Only Event Log   |                                      |
|  | (GENESIS/SPAWN/SPLIT/   |                                      |
|  |  LINK/REINFORCE/TICK)   |                                      |
|  +------------+------------+                                      |
+---------------|---------------------------------------------------+
                v
+-------------------------------------------------------------------+
|  JSONL Persistence (canonical sorted-key JSON + SHA-256 chain)    |
|  prev_hash -> entry_hash (exact bytes stay content-addressed)     |
+-------------------------------------------------------------------+
```

### Data flow
1. **Write path:** caller invokes `spawn`/`split`/`link`/`reinforce`/`tick` → `SphereMemory` validates caps (`max_nodes`, `max_depth`) and cue deduplication → computes canonical SHA-256 `entry_hash` over `(prev_hash, seq, op, tick, body)` → applies the event to live `nodes`/`edges`/`adj` → appends to `log` and updates `head_hash`.
2. **Read path:** caller supplies `(cue_theta_urad, cue_phi_urad)` → scores every non-genesis node (optionally restricted to `working_radius`) → runs 1-hop spreading activation across `adj` weighted by `decay * edge.weight` → returns top-K `(node_id, score)`.
3. **Recovery / audit path:** `load_log(path)` streams JSONL line by line, recomputes every `entry_hash` and `prev_hash`, rejects any mismatch immediately, and replays `_apply()` to reconstruct the exact live sphere.

### Storage choices
- **Source of truth:** canonical append-only JSONL hash chain (Cambium-inspired). Human-inspectable, diffable, trivially verified with stdlib `hashlib`.
- **Live index:** Python dicts with `@dataclass(slots=True)` for `Node` and `Edge`.
- **Payload separation:** raw evidence bytes are **not** stored inside `Node`; only their SHA-256 `payload_hash` is sealed in the chain.

---

## 3. Deep Dive

### Data model & coordinate encoding
- Angles are stored as **fixed-point micro-radians** (`theta_urad` in `[0, 6_283_185]`, `phi_urad` in `[0, 3_141_593]`) to eliminate cross-platform floating-point serialization drift when hashing.
- Radius is **computed on read**, never stored:
  - `log` (default): `r = max(0.0, ln(1 + (t_now - t0) * radial_step) - pull)`
  - `linear` (baseline): `r = max(0.0, (t_now - t0) * radial_step - pull)`
- This avoids the IEEE 754 `float64` precision cliff of Poincaré ball models (`1 / (1 - r^2)` near `r -> 1`).

### Dual-link immutability (chain vs. delta)
- **Rigid bones (`chain` edges + `prev_hash`):** seal birth coordinates, parent lineage, and `payload_hash` permanently.
- **Living muscles (`REINFORCE` and `LINK` events):** learning appends new events instead of editing old nodes. Replaying the log reproduces the exact live `pull` and edge weights with a cryptographic receipt for every change.

### Caching & compaction
- `compact(cold_radius, max_pull=0.0)` evicts unreinforced leaf nodes (`depth >= 2`, no live children, `radius > cold_radius`, `pull <= max_pull`) from live `nodes`/`edges`/`adj`.
- `self.log` is untouched, so `save_log()` + `load_log()` performs lossless re-hydration (`21.73 ms` for 1,420 log entries in Experiment 004).

### Error handling & invariants
- `spawn()` past `max_nodes` or `max_depth` raises `OverflowError` (fail-closed; no partial append).
- `split()` past caps or with a duplicate `(parent, cue)` returns `None` cleanly.
- `load_log()` raises `ValueError` on the first sequence gap, broken `prev_hash`, or tampered `entry_hash`.
- Self-links and unknown node IDs raise `ValueError` / `KeyError`.

---

## 4. Scale and Reliability

### Measured load profile (Experiments 003–005, Run 2)
- **At 2,000 nodes / 1,999 edges:** `recall()` = `4.82 ms` (using cached unit vectors `(ux, uy, uz)` + `exp(-ang/0.04)` early-exit; Run 1 baseline was `21.21 ms`), `verify_chain()` = `130.20 ms`, peak `tracemalloc` = `3,690.8 KB`, `max_r = 6.44` (vs. `129.25` under linear expansion at only 100 battles).
- **At 1,201 nodes compacted (`cold_radius=3.5`):** `51.1%` nodes evicted (`614`), `40.7%` live graph RAM saved, `60.0%` top-5 recall overlap retained (down from `76.0%` with the sharper kernel), `100%` lossless replay in `23.27 ms`.
- **Tamper resilience:** `6/6` (`100%`) injected corruptions caught before state was accepted.
- **Observed bottleneck:** `recall()` is `O(N)` over live nodes (`0.91 ms` at 401 nodes → `4.82 ms` at 2,000 nodes). Beyond `~10,000` live nodes, a linear Python scan will approach the `25 ms` budget.

### Assumptions
- Single-writer process (no concurrent multi-process file locking yet).
- Awake-time clock (`t_now` advances on events, not wall-clock time).
- Exact payload bytes and boolean safety gates (scope allowlists, HITL, `verified` finding status) are enforced outside `SphereMemory`.

---

## 5. Trade-off Analysis

| Dimension | `sphere-memory` | SQLite Beta-Binomial | Vector RAG |
|---|---|---|---|
| Exact-key lookup | **Strong (`10/10` Run 2)** with sharp `exp(-ang/0.04)` kernel (was `5/10` with flat kernel) | **Strong (`10/10` hit@5)** | Moderate |
| Noisy / paraphrased text (Exp 006) | **Pure 2-angle fails (`80–100%` FP)**; **hybrid lexical+sphere wins (`100%` mild & mh_m, `45.7/46.7%` para, `0%` FP, `0.013 ms`)** | **Fails (`0%` exact match)** | Strong (needs embedding model) |
| Multi-hop linked recall | **Strong (`10/10` LLM & hit@5)** via 1-hop spreading activation | **Weak (`0/10` without edge table/JOIN)** | Weak (flat cosine) |
| Reinforced-winner vs. decoy | **Strong (`10/10`)** via `pull` | **Strong (`10/10`)** via posterior | Weak (no outcome weight) |
| Write / query speed (CPU) | `4.25 ms` / `0.028 ms` (Run 2; `0.013 ms` hybrid token+sphere) | **`0.68 ms` / `0.011 ms`** | Medium + embedding cost |
| Forensic tamper-evidence | **Built-in (`6/6` SHA-256 chain)** | Requires separate audit table | None built-in |
| Dependencies | Zero (stdlib) | Zero (stdlib) | Embedding model + index |

### Architectural recommendation (what to adopt vs. skip)
- **Final Verdict: `CLOSED — GO FOR HYBRID` (do not replace SQLite with raw 2-angle text encoding):** while the tuned `exp(-ang/0.04)` kernel fixed exact-key recall (`10/10`, `100%` LLM accuracy in Run 2), Experiment 006 proved that projecting raw messy text into only 2 angles (`exact_hash_sphere`, `simhash_2d_sphere`) fails with `80–100%` false positives.
- **Adopt the hybrid:** keep SQLite for exact lookups and deterministic safety gates, seed activation with **sector + token/MinHash overlap** (e.g. Aconitum's `brain/near_dup.py` + normalized tags), and borrow the three winning mechanisms proven here:
  1. **Outcome-weighted `pull` / recency decay** (fixes reinforced-winner ranking).
  2. **Explicit transition/parent-child edges with 1-hop spreading activation** (lifts multi-hop recall from `0/10` to `10/10`).
  3. **Append-only SHA-256 hash-chained log** (or Aconitum's existing `audit-verify`) for tamper-evident battle history.
  - Combine **exact-key / keyword top-2** + **spreading-activation top-3** so direct exact matches never get crowded out by older reinforced hubs.

### What to revisit as it grows
- **At `>5k` live nodes:** replace the `O(N)` Python scan in `recall()` with a spatial index (HEALPix/S2 geodesic buckets or SQLite R-Tree) and/or move the hot loop to Rust.
- **For `verify_chain()`:** add periodic signed checkpoints/snapshots so startup only verifies the tail since the last checkpoint instead of re-hashing every historical entry.
- **For multi-process access:** add `fcntl.flock` / atomic rename writes or a dedicated single-writer daemon.
- **For LLM speed:** keep a **stable static prefix** ahead of dynamic recalled lines so `llama.cpp` preserves KV prefix caching while still benefiting from the ~79% prompt-token reduction.

---

## Addendum — MITRE ATT&CK as the Deterministic Coordinate Encoder (2026-12-18)

Instead of introducing a dense neural embedding model to close Experiment 006's `~46%` heavy-paraphrase ceiling, Aconitum can reuse its existing offline, stdlib-only `investigation/mitre.py` taxonomy (CWE→CAPEC→ATT&CK, Prowler, and NVD crosswalks) as the deterministic encoder:

- **`theta_urad` (longitude):** MITRE ATT&CK **Tactic** (fixed kill-chain tactics).
- **`phi_urad` (latitude):** **Technique ID** (`T1595`, `T1190`, `T1110`), with **Sub-techniques** (`T1110.001`) and concrete tool steps as bounded `split()` children.
- **`r` (radius):** `max(0, ln(1 + age) - pull)`.
- **Fallback for unmapped recon:** small `(tool, port, service) -> Txxxx` crosswalk (or strict ATT&CK enum pick by the LLM), falling back to `hybrid_tok_sphere` / MinHash when no technique applies yet.

This preserves zero external dependencies, avoids VRAM competition with local 8B LLMs, enforces technique-only OPSEC (zero customer IPs/domains), and collapses zero-overlap paraphrases to the same exact technique ID. Formally proposed for Aconitum in `redworkflow/docs/adrs/ADR-022-mitre-hybrid-sphere-memory.md`.
