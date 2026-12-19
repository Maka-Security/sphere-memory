"""Experiment 003 — Scale & Cap Stress Test (1,000 synthetic battles, CPU)."""

from __future__ import annotations

import random
import time
import tracemalloc

from sphere_memory import SphereMemory, rad_to_urad

SECTORS = [(0.55, 1.15), (1.80, 1.50), (3.05, 1.35), (4.30, 1.75), (5.55, 1.10)]
CHECKPOINTS = {100, 250, 500, 750, 1000}


def main() -> None:
    rng = random.Random(42)
    tracemalloc.start()
    mem = SphereMemory(radius_mode="log", radial_step=0.25, max_nodes=2000, max_depth=3)

    overflows = 0
    capped_splits = 0

    print(
        f"{'battles':>7s} | {'nodes':>5s} | {'edges':>5s} | {'ovf':>4s} | {'cap_s':>5s} | "
        f"{'max_r':>6s} | {'rec_ms':>6s} | {'ver_ms':>6s} | {'peak_kb':>8s} | {'ok':>2s}"
    )
    print("-" * 88)

    for b in range(1, 1001):
        bt, bp = rng.choice(SECTORS)
        try:
            p = mem.spawn(
                theta_urad=rad_to_urad(bt + rng.gauss(0.0, 0.15)),
                phi_urad=rad_to_urad(bp + rng.gauss(0.0, 0.15)),
                kind="battle",
                payload=f"battle-{b}",
            )
            for s in range(3):
                c = mem.split(
                    p.id,
                    cue=f"step-{b}-{s}",
                    dtheta_urad=rad_to_urad(rng.gauss(0.0, 0.04)),
                    dphi_urad=rad_to_urad(rng.gauss(0.0, 0.04)),
                )
                if c is None:
                    capped_splits += 1
        except OverflowError:
            overflows += 1
            mem.tick(1)

        if b in CHECKPOINTS:
            tr0 = time.perf_counter()
            for _ in range(25):
                qt, qp = rng.choice(SECTORS)
                mem.recall(rad_to_urad(qt), rad_to_urad(qp), top_k=8, metric="angular")
            rec_ms = (time.perf_counter() - tr0) * 1000.0 / 25.0

            tv0 = time.perf_counter()
            ok, _ = mem.verify_chain()
            ver_ms = (time.perf_counter() - tv0) * 1000.0

            max_r = max(mem.radius(nid) for nid in mem.nodes if nid != "G0")
            _, peak_b = tracemalloc.get_traced_memory()
            print(
                f"{b:7d} | {len(mem.nodes):5d} | {len(mem.edges):5d} | {overflows:4d} | {capped_splits:5d} | "
                f"{max_r:6.2f} | {rec_ms:6.2f} | {ver_ms:6.2f} | {peak_b / 1024.0:8.1f} | {str(ok)[0]:>2s}"
            )

    tracemalloc.stop()


if __name__ == "__main__":
    main()
