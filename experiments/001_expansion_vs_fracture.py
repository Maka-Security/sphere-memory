"""Experiment 001 — Linear vs. Log Expansion and Euclidean vs. Angular Linking.

Replays 100 synthetic battles under strict safety caps (max_nodes=2000,
max_depth=3) and measures connectivity (heat-death check), recall latency,
peak memory (tracemalloc), and SHA-256 chain verification time.
"""

from __future__ import annotations

import math
import random
import time
import tracemalloc
from typing import Literal

from sphere_memory import SphereMemory, angular_distance_rad, rad_to_urad

SECTORS = [
    ("recon", 0.5, 1.2),
    ("web", 1.8, 1.5),
    ("auth", 3.1, 1.3),
    ("iot", 4.4, 1.8),
    ("reverse", 5.5, 1.1),
]


def run_trial(
    radius_mode: Literal["linear", "log"],
    link_mode: Literal["euclidean", "angular+chain"],
    *,
    battles: int = 100,
    seed: int = 42,
) -> dict[str, object]:
    rng = random.Random(seed)
    tracemalloc.start()
    t_start = time.perf_counter()

    mem = SphereMemory(
        radius_mode=radius_mode,
        radial_step=0.25,
        max_nodes=2000,
        max_depth=3,
    )

    battle_nodes: list[str] = []
    for b in range(battles):
        name, base_t, base_p = rng.choice(SECTORS)
        th = rad_to_urad(base_t + rng.gauss(0.0, 0.18))
        ph = rad_to_urad(base_p + rng.gauss(0.0, 0.18))
        p = mem.spawn(theta_urad=th, phi_urad=ph, kind="battle", payload=f"battle-{b}-{name}")
        battle_nodes.append(p.id)

        # Spawn 2-4 sub-particles (steps/ports) per battle
        for s in range(rng.randint(2, 4)):
            c = mem.split(
                p.id,
                cue=f"{name}-step-{s}",
                dtheta_urad=rad_to_urad(rng.gauss(0.0, 0.05)),
                dphi_urad=rad_to_urad(rng.gauss(0.0, 0.05)),
                kind="step",
            )
            if c is not None and rng.random() < 0.35:
                mem.reinforce(c.id, 0.6)
                mem.split(
                    c.id,
                    cue=f"finding-{b}-{s}",
                    dtheta_urad=rad_to_urad(rng.gauss(0.0, 0.02)),
                    dphi_urad=rad_to_urad(rng.gauss(0.0, 0.02)),
                    kind="finding",
                )

    # Link recent battles against older battles using the tested link metric
    assoc_links = 0
    for i, aid in enumerate(battle_nodes):
        if i == 0:
            continue
        an = mem.nodes[aid]
        for bid in battle_nodes[:i]:
            bn = mem.nodes[bid]
            if link_mode == "euclidean":
                d = mem.euclidean_distance(aid, bid)
                if d <= 1.5:
                    mem.link(aid, bid, kind="assoc", weight=round(1.0 / (1.0 + d), 4))
                    assoc_links += 1
            else:
                ang = angular_distance_rad(an.theta_urad, an.phi_urad, bn.theta_urad, bn.phi_urad)
                if ang <= 0.35:
                    mem.link(aid, bid, kind="assoc", weight=round(1.0 / (1.0 + ang), 4))
                    assoc_links += 1

    # Measure battle-node connectivity (assoc-only vs total)
    assoc_deg = {nid: 0 for nid in battle_nodes}
    for (src, dst, kind) in mem.edges:
        if kind == "assoc":
            if src in assoc_deg:
                assoc_deg[src] += 1
            if dst in assoc_deg:
                assoc_deg[dst] += 1
    avg_assoc = sum(assoc_deg.values()) / len(battle_nodes)
    isolated_assoc = sum(1 for v in assoc_deg.values() if v == 0) / len(battle_nodes)

    total_deg = {nid: len(mem.adj.get(nid, ())) for nid in battle_nodes}
    avg_total = sum(total_deg.values()) / len(battle_nodes)

    # Recall latency (50 queries)
    metric = "euclidean" if link_mode == "euclidean" else "angular"
    t_rec = time.perf_counter()
    for _ in range(50):
        _, bt, bp = rng.choice(SECTORS)
        mem.recall(rad_to_urad(bt), rad_to_urad(bp), top_k=8, metric=metric)
    recall_ms = (time.perf_counter() - t_rec) * 1000.0 / 50.0

    # Chain verification time
    t_ver = time.perf_counter()
    ok, _ = mem.verify_chain()
    verify_ms = (time.perf_counter() - t_ver) * 1000.0

    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    elapsed_ms = (time.perf_counter() - t_start) * 1000.0

    max_r = max(mem.radius(nid) for nid in battle_nodes)
    return {
        "config": f"{radius_mode:6s} | {link_mode:13s}",
        "nodes": len(mem.nodes),
        "edges": len(mem.edges),
        "assoc": assoc_links,
        "avg_assoc_deg": round(avg_assoc, 2),
        "iso_assoc_pct": round(isolated_assoc * 100.0, 1),
        "avg_total_deg": round(avg_total, 2),
        "max_r": round(max_r, 2),
        "recall_ms": round(recall_ms, 3),
        "verify_ms": round(verify_ms, 2),
        "peak_kb": round(peak_bytes / 1024.0, 1),
        "elapsed_ms": round(elapsed_ms, 1),
        "chain_ok": ok,
        "log_len": len(mem.log),
    }


def main() -> None:
    configs: list[tuple[Literal["linear", "log"], Literal["euclidean", "angular+chain"]]] = [
        ("linear", "euclidean"),
        ("linear", "angular+chain"),
        ("log", "euclidean"),
        ("log", "angular+chain"),
    ]
    rows = [run_trial(rm, lm) for rm, lm in configs]
    header = (
        f"{'config':22s} | {'nodes':>5s} | {'edges':>5s} | {'assoc':>5s} | "
        f"{'avg_a':>5s} | {'iso%':>5s} | {'avg_t':>5s} | {'max_r':>6s} | "
        f"{'rec_ms':>6s} | {'ver_ms':>6s} | {'peak_kb':>7s} | {'ok':>2s}"
    )
    print(header)
    print("-" * len(header))
    for r in rows:
        print(
            f"{r['config']:22s} | {r['nodes']:5d} | {r['edges']:5d} | {r['assoc']:5d} | "
            f"{r['avg_assoc_deg']:5.2f} | {r['iso_assoc_pct']:5.1f} | {r['avg_total_deg']:5.2f} | "
            f"{r['max_r']:6.2f} | {r['recall_ms']:6.3f} | {r['verify_ms']:6.2f} | "
            f"{r['peak_kb']:7.1f} | {str(r['chain_ok'])[0]:>2s}"
        )


if __name__ == "__main__":
    main()
