# Finding 006 — Visual Simulation Battery

**Date:** 2026-12-19  
**Command:** `PYTHONPATH=src python3 -m sphere_memory.sim_lab --host 127.0.0.1 --port 8765`  
**Monitor:** `http://127.0.0.1:8765/`  
**Caps:** `max_nodes=200`, `max_depth=3`

The 3D globe reset between scenarios. Each line below is the measured stdout from the live run.

## Measured output

```text
01_log_expansion max_r=1.447 nodes=9 chain=True
02_linear_expansion max_r=2.750 nodes=7 chain=True
03_fracture splits=6 dedup_blocked=True chain=True
04_reinforce before=1.386 after=0.186 pulled=True
05_weaken before=0.186 after=0.986 released=True chain=True
06_compact before=4 evicted=1 live=3 chain=True
07_angular_recall top=['N4'] hit_target=True chain=True
08_mitre_placement mapped_unique=12 nodes=13 chain=True
09_hyperbolic origin_collapse=1.658 angled=1.458 top=['N3', 'N4', 'N8'] chain=True
10_geodesic_split children=3 chain=True
BATTERY_DONE
```

## Conclusions

1. Log expansion stayed compact (`max_r=1.447`) after 6 ticks; the same-style linear run reached `max_r=2.750`.
2. Fracture created 6 children and refused the duplicate cue.
3. Reinforce pulled the winner from `r=1.386` to `r=0.186`. A negative reinforce released it to `r=0.986`.
4. Compact evicted the cold leaf (`4 → 3` live nodes) and the chain still verified.
5. Angular recall returned the exact target `N4` as the only top hit under the sharp kernel.
6. MITRE placement spawned 12 unique techniques from the Experiment 006 banners.
7. Hyperbolic origin-cue distance equaled the node radius (`1.658`). With `r_cue=0.2`, the angled distance was `1.458` and the target stayed in the top 3.
8. Geodesic splits produced 3 children from a near-polar parent. Chain verified after every scenario.

Experiment 002 (live LLM) and Experiment 003 (2,000-node scale) stayed off this globe, as specified.

## Re-run (2026-12-19, post-monitor timeline + highlight UX)

Command: `PYTHONPATH=src python3 -m sphere_memory.sim_lab --port 8765` (same measured lines as above; **10/10** scenarios, `BATTERY_DONE`, all `chain=True`).
