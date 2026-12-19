# Finding 000 — Initial Theory, Design Constraints, and Risks

**Date:** 2026-12-18  
**Type:** Baseline theory (pre-benchmark)

## 1. Spherical coordinate storage (`r = 0` is now)

Storing nodes in spherical coordinates `(r, theta_urad, phi_urad)` rather than Cartesian `(x, y, z)` provides two structural advantages:

1. **O(1) expansion:** each node records only its birth tick `t0`, permanent fixed-point micro-radian angles `(theta_urad, phi_urad)`, and accumulated reinforcement `pull`. Advancing time requires incrementing a single counter `t_now += 1` — zero coordinate rewrites.
   - Linear mode: `r = max(0, (t_now - t0) * step - pull)`
   - Log mode: `r = max(0, ln(1 + (t_now - t0) * step) - pull)`
2. **Deterministic hashing:** fixed-point integers (`theta_urad` in `[0, 6_283_185]`, `phi_urad` in `[0, 3_141_593]`) serialize identically across CPUs and Python versions, allowing every node's birth record to be sealed cleanly in a SHA-256 hash chain.

**Awake-time clock:** `t_now` advances on events (and optional active ticks) rather than raw wall-clock time so powering off the machine does not leave empty multi-day voids in the sphere.

## 2. Dual-link pattern (preventing silent drift)

Sealing a node's birth coordinate with `prev_hash` guarantees it cannot silently drift or be tampered with. To preserve learning without breaking the chain, we separate two link classes:

- **Chain links (rigid bones):** `prev_hash` → `entry_hash` seals the immutable birth event (`SPAWN` / `SPLIT`), parent lineage, `t0`, `(theta_urad, phi_urad)`, and `payload_hash`.
- **Delta / spring links (living muscles):** learning appends new events (`REINFORCE`, `LINK`) to the chain. The live state is the deterministic replay of the chain: every change to a node's `pull` or edge weight has a cryptographic receipt and timestamp.

## 3. Exactness boundary (for Aconitum)

From prior research, continuous spatial memory excels at associative recall and fails at exact forensic/compliance queries. Two things must **never** be approximated by geometric distance:

- **Raw evidence bytes:** stored by content hash (SHA-256); particles hold only `payload_hash`.
- **Boolean safety gates:** CIDR/domain scope allowlists, HITL approval, and `verified` vs. `unverified` finding status remain strict deterministic checks.

## 4. Two predicted failure modes (and three brakes)

1. **Heat death (over-expansion / dilution):** under linear `r = k * t`, surface area scales as `R^2` and volume as `R^3`. Fixed-Euclidean neighbor links eventually snap into disconnected dust, and older particles born at the same angle drift apart.
2. **Runaway fracture (cascade exhaustion):** unbounded splitting (`1 -> 3 -> 9 -> 27 -> ...`) triggered by empty clock ticks causes exponential node/edge growth and RAM exhaustion.

**Proposed brakes:**
1. **Logarithmic expansion** `r = ln(1 + age)` (fast separation near `t = 0`, slow drift for older memories).
2. **Angular similarity + explicit chain links** (angles stay invariant as `r` grows; `prev_hash` / `parent` links never snap).
3. **Hard conservation caps + information-triggered splits** (`max_depth`, `max_nodes`, and splitting only on distinct new cues; future work: outer-rim coarse-graining/compaction to disk).

## 5. Reference baseline snapshot (`seed=42`, 60-second expansion)

Computed before building the engine using uniform spherical sampling (`theta = 2*pi*u`, `phi = arccos(2*v - 1)`), origin `(0, 0, 0)`, and linear radius `R(t) = 0.1 * t`:

```text
t= 0s | dot           | R=0.00 | primary= 1 | sub= 0 | edges= 0
t=12s | circle        | R=1.20 | primary= 1 | sub= 0 | edges= 0
t=28s | globe         | R=2.80 | primary= 1 | sub= 0 | edges= 0
t=42s | particles     | R=4.20 | primary= 8 | sub= 0 | edges= 0
t=52s | sub-particles | R=5.20 | primary= 8 | sub=24 | edges= 0
t=60s | linked-web    | R=6.00 | primary= 8 | sub=24 | edges=34
```

At `t = 60s`: 8 primary particles (`P0..P7`), 24 child sub-particles (`P0.0..P7.2`, offset `0.65..1.15`), and 34 edges (24 parent-child + 10 deduplicated `k=2` nearest-neighbor mesh edges, distances ranging from `2.476` for `P0--P4` to `8.475` for `P2--P3`).
