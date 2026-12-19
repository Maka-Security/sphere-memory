# System Design — `sphere-memory`

Structured using the 5-part System Design framework (Requirements, High-Level Design, Deep Dive, Scale & Reliability, Trade-off Analysis), grounded in measured results from Experiments `001`–`005` (2026-12-18).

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
- **Recall latency:** `< 25 ms` at `max_nodes=2000` (measured: `21.21 ms` in Experiment 003).
- **Tamper detection:** `100%` detection of coordinate flips, payload hash changes, tick edits, delta edits, deletions, and line swaps (measured: `6/6` in Experiment 005).
- **LLM efficiency:** reduce `prompt_tokens_per_correct_answer` vs. raw recency dump without spiking abstention false positives (measured: `250.2` vs `2242.1 tok/ok`, `0.0%` FP in Experiment 002).
- **Footprint:** single-digit MB RAM for thousands of nodes (measured: `3.91 MB` peak `tracemalloc` at 2,000 nodes).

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

### Measured load profile (Experiments 003–005)
- **At 2,000 nodes / 1,999 edges:** `recall()` = `21.21 ms`, `verify_chain()` = `133.08 ms`, peak `tracemalloc` = `3,908.8 KB`, `max_r = 6.44` (vs. `129.25` under linear expansion at only 100 battles).
- **At 1,201 nodes compacted (`cold_radius=3.5`):** `51.1%` nodes evicted (`614`), `39.9%` live graph RAM saved, `76.0%` top-5 recall overlap retained, `100%` lossless replay in `21.73 ms`.
- **Tamper resilience:** `6/6` (`100%`) injected corruptions caught before state was accepted.
- **Observed bottleneck:** `recall()` is `O(N)` over live nodes (`3.86 ms` at 401 nodes → `21.21 ms` at 2,000 nodes). Beyond `~5,000–10,000` live nodes, a linear Python scan will exceed the `25 ms` budget.

### Assumptions
- Single-writer process (no concurrent multi-process file locking yet).
- Awake-time clock (`t_now` advances on events, not wall-clock time).
- Exact payload bytes and boolean safety gates (scope allowlists, HITL, `verified` finding status) are enforced outside `SphereMemory`.

---

## 5. Trade-off Analysis

| Dimension | `sphere-memory` | SQLite Beta-Binomial | Vector RAG |
|---|---|---|---|
| Exact-key lookup | **Weak (`5/10` LLM, `6/10` hit@5)** — heavy `pull` can crowd out new unreinforced cues in same sector | **Strong (`10/10` hit@5)** | Moderate |
| Multi-hop linked recall | **Strong (`10/10` LLM & hit@5)** via 1-hop spreading activation | **Weak (`0/10` without edge table/JOIN)** | Weak (flat cosine) |
| Reinforced-winner vs. decoy | **Strong (`10/10`)** via `pull` | **Strong (`10/10`)** via posterior | Weak (no outcome weight) |
| Write / query speed (CPU) | `4.22 ms` / `0.181 ms` | **`0.70 ms` / `0.011 ms`** (~16x faster query) | Medium + embedding cost |
| Forensic tamper-evidence | **Built-in (`6/6` SHA-256 chain)** | Requires separate audit table | None built-in |
| Dependencies | Zero (stdlib) | Zero (stdlib) | Embedding model + index |

### Architectural recommendation (what to adopt vs. skip)
- **Do NOT replace SQLite** with `sphere-memory` as Aconitum's sole store: pure geometric recall dropped direct recent exact-cue accuracy from `10/10` to `5/10` because heavily reinforced older nodes in the same sector crowded out fresh `top_k=5` slots.
- **Adopt the hybrid (`PARTIAL` verdict):** keep SQLite for exact lookups and deterministic safety gates, and borrow the three winning mechanisms proven here:
  1. **Outcome-weighted `pull` / recency decay** (fixes reinforced-winner ranking).
  2. **Explicit transition/parent-child edges with 1-hop spreading activation** (lifts multi-hop recall from `0/10` to `10/10`).
  3. **Append-only SHA-256 hash-chained log** (or Aconitum's existing `audit-verify`) for tamper-evident battle history.
  - Combine **exact-key / keyword top-2** + **spreading-activation top-3** so direct exact matches never get crowded out by older reinforced hubs.

### What to revisit as it grows
- **At `>5k` live nodes:** replace the `O(N)` Python scan in `recall()` with a spatial index (HEALPix/S2 geodesic buckets or SQLite R-Tree) and/or move the hot loop to Rust.
- **For `verify_chain()`:** add periodic signed checkpoints/snapshots so startup only verifies the tail since the last checkpoint instead of re-hashing every historical entry.
- **For multi-process access:** add `fcntl.flock` / atomic rename writes or a dedicated single-writer daemon.
- **For LLM speed:** keep a **stable static prefix** ahead of dynamic recalled lines so `llama.cpp` preserves KV prefix caching while still benefiting from the ~79% prompt-token reduction.
