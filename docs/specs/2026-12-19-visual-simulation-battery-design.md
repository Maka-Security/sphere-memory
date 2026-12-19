# Design — Visual Simulation Battery

**Date:** 2026-12-19  
**Repo:** `/mnt/seagate/maka/projects/PycharmProjects/sphere-memory`  
**Status:** Approved; implementation follows this spec  
**Depends on:** view-only 3D monitor at `127.0.0.1:8765`

## Goal

Drive the live 3D globe through a battery of capped simulations, one scenario at a time, so expansion, fracture, learning, compaction, recall, MITRE placement, hyperbolic scoring, and geodesic splits can be watched as the sphere changes. Record every measured outcome, including failures.

## Out of scope

- Live LLM Experiment 002 on the globe
- 2,000-node Experiment 003 on the globe
- Aconitum runtime wiring
- New Python packages, Three.js, or a non-loopback bind

---

## 1. Requirements

### Functional requirements

- Replace the idle demo with a simulation harness that owns one `SphereMemory`.
- Reset the sphere between scenarios.
- Autoplay events with a short delay so growth is visible; Pause and Next remain available.
- Show scenario name, step, and last metric on the HUD.
- Highlight recalled nodes during recall scenarios.
- Keep `max_nodes=200`, `max_depth=3` for every watchable scenario.
- Keep the hash chain intact; `verify_chain()` after every scenario.
- Implement and watch:
  1. log expansion
  2. linear expansion
  3. bounded fracture
  4. reinforce pull
  5. failure weakening (`REINFORCE` with negative delta)
  6. compact
  7. angular recall highlight
  8. MITRE placement of the Experiment 006 stored banners
  9. MITRE wrap/spacing revision
  10. hyperbolic recall
  11. geodesic splits
- Write measured stdout to `docs/findings/006-visual-simulation-battery.md` and index it in `FINDINGS.md`.

### Constraints

- Python 3.11+ stdlib only in `src/sphere_memory/`.
- Synthetic / public ATT&CK data only.
- Monitor binds `127.0.0.1` only.
- Default `recall()` stays the current angular kernel unless a scenario asks for hyperbolic scoring.
- Old logs without a geodesic flag still replay with additive splits.

### Hyperbolic honesty

A cue at `r = 0` makes hyperbolic distance collapse to the node's radius:

```text
cosh(d) = cosh(0) cosh(r) - sinh(0) sinh(r) cos(ang) = cosh(r)
```

The hyperbolic scenario therefore places the cue at `r_cue = 0.2` so angle still matters, and also records the origin-cue collapse as a measured result.

---

## 2. High-Level Design

```text
sim_lab battery thread
        |
        v
 live SphereMemory  --snapshot(+scenario, highlights)-->  3D monitor
        |
        +--> findings markdown
```

`python3 -m sphere_memory.sim_lab` starts the loopback monitor and the battery. The page polls `/snapshot` as today.

---

## 3. Deep Dive

### Engine additions

- `hyperbolic_distance(a, b)` using the hyperbolic law of cosines and cached unit vectors.
- `recall(..., metric="angular"|"hyperbolic")`. Hyperbolic mode scores `1 / (1 + d)` from a cue placed at `r_cue`.
- `split(..., geodesic=False)`. When true, the child is a true angular offset from the parent direction, then converted back to `(theta_urad, phi_urad)`.
- Negative reinforce already works: `pull = max(0, pull + delta)`.

### MITRE placement revision

- 15 longitude slots for 14 tactics, leaving a gap between Impact and Recon.
- Techniques grouped by tactic; `phi` spreads inside that tactic's band instead of global table order.

### Snapshot extras

Existing node fields stay. Snapshot adds `scenario`, `step`, `paused`, and `highlights` (node ids).

### Tests

- Hyperbolic origin cue: distance equals node radius within `1e-9`.
- Hyperbolic cue at `r=0.2`: two nodes at different angles get different distances.
- Geodesic split: child angular distance from parent equals the requested step within micro-radian rounding.
- Additive split remains the default and old behavior.
- MITRE Impact and Recon are no longer one tactic-step apart.
- Same technique still maps to one coordinate pair.
- Monitor page still loopback-only; snapshot includes `scenario`.

---

## 4. Scale and Reliability

Watchable cap is 200 nodes. Canvas 2D remains enough. Battery is single-process. Tamper refusal and loopback bind stay unchanged.

---

## 5. Trade-off Analysis

| Decision | Choice | Trade-off |
|----------|--------|-----------|
| Playback | Autoplay with Pause/Next | Watchable without clicking every event |
| Globe cap | 200 nodes | Readable; 2k scale stays numeric |
| Default recall | Unchanged angular kernel | Hyperbolic is a measured scenario, not a silent swap |
| Hyperbolic cue | `r=0.2` plus origin-collapse measurement | Avoids a false "angle doesn't matter" implementation bug |
| Geodesic | Opt-in flag on `split()` | Old logs still replay |

## Success

The battery runs on `127.0.0.1:8765`, each scenario visibly changes the globe, pytest covers the new math contracts, and findings record the measured lines.
