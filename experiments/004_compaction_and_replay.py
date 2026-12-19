"""Experiment 004 — Outer-Rim Compaction & Full Replay (300 battles, CPU)."""

from __future__ import annotations

import gc
import random
import sys
import tempfile
import time
from pathlib import Path

from sphere_memory import SphereMemory, rad_to_urad

SECTORS = [(0.55, 1.15), (1.80, 1.50), (3.05, 1.35), (4.30, 1.75), (5.55, 1.10)]


def _live_graph_bytes(mem: SphereMemory) -> int:
    total = sys.getsizeof(mem.nodes) + sys.getsizeof(mem.edges) + sys.getsizeof(mem.adj)
    for n in mem.nodes.values():
        total += sys.getsizeof(n)
    for e in mem.edges.values():
        total += sys.getsizeof(e)
    for nbrs in mem.adj.values():
        total += sys.getsizeof(nbrs)
    return total


def main() -> None:
    rng = random.Random(42)
    mem = SphereMemory(radius_mode="log", radial_step=0.25, max_nodes=2500, max_depth=3)

    for b in range(300):
        bt, bp = rng.choice(SECTORS)
        p = mem.spawn(
            theta_urad=rad_to_urad(bt + rng.gauss(0.0, 0.12)),
            phi_urad=rad_to_urad(bp + rng.gauss(0.0, 0.12)),
            kind="battle",
            payload=f"b-{b}",
        )
        for s in range(3):
            c = mem.split(
                p.id,
                cue=f"s-{b}-{s}",
                dtheta_urad=rad_to_urad(rng.gauss(0.0, 0.04)),
                dphi_urad=rad_to_urad(rng.gauss(0.0, 0.04)),
            )
            if c is not None and rng.random() < 0.25:
                mem.reinforce(c.id, 1.5)

    queries = [(rad_to_urad(bt), rad_to_urad(bp)) for bt, bp in SECTORS] * 6
    before_hits = [set(nid for nid, _ in mem.recall(qt, qp, top_k=5)) for qt, qp in queries]
    before_nodes = len(mem.nodes)
    before_edges = len(mem.edges)
    gc.collect()
    before_bytes = _live_graph_bytes(mem)

    with tempfile.TemporaryDirectory() as td:
        log_path = Path(td) / "sphere.jsonl"
        mem.save_log(log_path)
        log_kb = log_path.stat().st_size / 1024.0

        stats = mem.compact(cold_radius=3.5, max_pull=0.0)
        gc.collect()
        after_bytes = _live_graph_bytes(mem)
        after_hits = [set(nid for nid, _ in mem.recall(qt, qp, top_k=5)) for qt, qp in queries]
        overlap = sum(len(a & b) for a, b in zip(before_hits, after_hits)) / (len(queries) * 5) * 100.0

        t0 = time.perf_counter()
        restored = SphereMemory.load_log(log_path)
        rehydrate_ms = (time.perf_counter() - t0) * 1000.0
        ok, msg = restored.verify_chain()

    node_drop = (before_nodes - stats["live_nodes"]) / before_nodes * 100.0
    byte_drop = (before_bytes - after_bytes) / before_bytes * 100.0
    print(f"before_nodes={before_nodes} before_edges={before_edges} live_bytes={before_bytes}")
    print(f"evicted_nodes={stats['evicted_nodes']} evicted_edges={stats['evicted_edges']} after_nodes={stats['live_nodes']} node_drop={node_drop:.1f}%")
    print(f"after_live_bytes={after_bytes} live_ram_saved={byte_drop:.1f}% log_file_kb={log_kb:.1f}")
    print(f"top5_recall_overlap_retained={overlap:.1f}%")
    print(f"rehydrated_nodes={len(restored.nodes)} rehydrate_ms={rehydrate_ms:.2f} head_match={restored.head_hash == mem.head_hash} chain_ok={ok} ({msg})")


if __name__ == "__main__":
    main()
