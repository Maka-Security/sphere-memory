# Ongoing Research Pillars

## Pillar 1: Geometric & Chain-Backed Cognitive Memory

**Status:** **`CLOSED — GO FOR HYBRID`** (isolated from Aconitum production code; ready for an ADR if/when integrated)  
**Started:** 2026-12-18 | **Closed:** 2026-12-18 (Experiments `001`–`006`; see [../FINDINGS.md](../FINDINGS.md))

### Core thesis

An autonomous-assisted investigation system (such as Aconitum) needs two properties that normally fight each other:

1. **Forensic integrity:** every observation, decision, and outcome must remain immutable, ordered, and tamper-evident (like Cambium's append-only hash chain).
2. **Associative, adaptive memory:** repeated "battles" should reshape what the system recalls first — keeping high-value patterns close to active attention while letting stale dead ends fade without erasing them.

**Proposed mechanism:** an egocentric expanding sphere anchored at `r = 0` (**now**), stored as fixed-point spherical coordinates `(theta_urad, phi_urad)` with birth tick `t0` and reinforcement `pull`, reconstructed from an append-only SHA-256 hash chain.

- `prev_hash` chain links act as **rigid bones** (sealing birth coordinates, parent lineage, and causal order).
- Appended `REINFORCE` and `LINK` delta events act as **living muscles** (pulling reinforced memories inward toward `r = 0` and strengthening edges without altering any prior hash).
- Exact payload bytes stay content-addressed by hash; boolean safety gates (scope allowlists, HITL approval, `verified` status) stay deterministic invariants outside geometric distance.

### Open hypotheses

- **H1 (Heat death under linear expansion):** linear `r = age` causes fixed-Euclidean neighborhoods to collapse into disconnected dust over 100+ battles, whereas logarithmic expansion `r = ln(1 + age)` combined with angular similarity + chain links preserves connectivity.
- **H2 (Bounded fracturing):** triggering `split()` only on distinct new cues with hard `max_depth` and `max_nodes` caps prevents exponential RAM growth while keeping sub-particle clusters meaningful.
- **H3 (O(1) time advancement & fast recall):** storing `t0` + `pull` instead of rewriting coordinates lets time advance in O(1) while keeping recall latency in the single-digit millisecond range for thousands of nodes in pure Python.
- **H4 (Auditability + plasticity):** deriving live positions from replaying an append-only hash chain preserves 100% tamper detection (`verify_chain()`) with zero silent drift.

### Exit criteria before considering Aconitum integration

1. **H1–H4** are tested and documented in `docs/findings/` on synthetic battle workloads (no regressions in connectivity, latency, or memory).
2. Coarse-graining / sleep compaction is proven for outer-rim sub-particles so live RAM stays bounded across 1,000+ simulated battles.
3. A side-by-side comparison against Aconitum's existing SQLite Beta-Binomial `action_outcomes` table shows a clear advantage (e.g., multi-hop recall quality, replayability, or operational simplicity) without weakening OPSEC or deterministic safety gates.
