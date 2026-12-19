"""Experiment 005 — Tamper Detection (6 corruptions) + SQLite Baseline (CPU)."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _synthetic import build_benchmark_dataset, encode_cue
from sphere_memory import SphereMemory


def part_a_tamper(mem: SphereMemory) -> None:
    print("=== PART A: TAMPER DETECTION (6 corruptions) ===")
    with tempfile.TemporaryDirectory() as td:
        base = Path(td) / "base.jsonl"
        mem.save_log(base)
        orig_lines = base.read_text(encoding="utf-8").splitlines()

        cases: list[tuple[str, list[str]]] = []

        # 1. Flip theta_urad by +1 on first SPAWN
        l1 = list(orig_lines)
        e = json.loads(l1[1])
        e["body"]["theta_urad"] += 1
        l1[1] = json.dumps(e)
        cases.append(("flip_theta_urad", l1))

        # 2. Alter payload_hash on first SPAWN
        l2 = list(orig_lines)
        e = json.loads(l2[1])
        e["body"]["payload_hash"] = "f" * 64
        l2[1] = json.dumps(e)
        cases.append(("alter_payload_hash", l2))

        # 3. Alter tick on entry 2
        l3 = list(orig_lines)
        e = json.loads(l3[2])
        e["tick"] += 1
        l3[2] = json.dumps(e)
        cases.append(("alter_tick", l3))

        # 4. Alter REINFORCE delta on first REINFORCE entry
        l4 = list(orig_lines)
        ridx = next(i for i, ln in enumerate(l4) if json.loads(ln)["op"] == "REINFORCE")
        e = json.loads(l4[ridx])
        e["body"]["delta"] += 0.5
        l4[ridx] = json.dumps(e)
        cases.append(("alter_reinforce_delta", l4))

        # 5. Delete 1 middle line
        l5 = list(orig_lines)
        del l5[len(l5) // 2]
        cases.append(("delete_middle_line", l5))

        # 6. Swap 2 adjacent lines
        l6 = list(orig_lines)
        l6[3], l6[4] = l6[4], l6[3]
        cases.append(("swap_adjacent_lines", l6))

        caught = 0
        for name, lines in cases:
            p = Path(td) / f"{name}.jsonl"
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            try:
                SphereMemory.load_log(p)
                print(f"  {name:22s}: MISSED")
            except ValueError as exc:
                caught += 1
                print(f"  {name:22s}: CAUGHT ({exc})")
        print(f"tamper_caught={caught}/{len(cases)}")


def part_b_sqlite() -> None:
    print("\n=== PART B: SPHERE-MEMORY VS SQLITE BETA-BINOMIAL (100 battles, 40 queries) ===")
    t0 = time.perf_counter()
    mem, records, texts, questions = build_benchmark_dataset(seed=42)
    sphere_write_ms = (time.perf_counter() - t0) * 1000.0

    # Build in-memory SQLite equivalent
    ts0 = time.perf_counter()
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE outcomes (seq INTEGER PRIMARY KEY, node_id TEXT, sector TEXT, cue_key TEXT, tool TEXT, success INTEGER, text TEXT)"
    )
    conn.execute("CREATE INDEX idx_cue ON outcomes(cue_key)")
    conn.executemany(
        "INSERT INTO outcomes VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(r.seq, r.node_id, r.sector, r.cue_key, r.tool, None if r.success is None else int(r.success), r.text) for r in records],
    )
    conn.commit()
    sqlite_write_ms = (time.perf_counter() - ts0) * 1000.0

    # Retrieval hit-rate@5 (does the top-5 contain the expected tool string?)
    def _eval_sphere() -> tuple[dict[str, int], float]:
        hits = {"direct": 0, "reinforced": 0, "multihop": 0}
        t = time.perf_counter()
        for q in questions:
            if q.category == "abstention":
                continue
            ct, cp = encode_cue(q.sector, q.cue_key)
            top = mem.recall(ct, cp, top_k=5, metric="angular")
            blob = " ".join(texts.get(nid, "") for nid, _ in top)
            if f"tool={q.expected}" in blob:
                hits[q.category] += 1
        return hits, (time.perf_counter() - t) * 1000.0 / 30.0

    def _eval_sqlite() -> tuple[dict[str, int], float]:
        hits = {"direct": 0, "reinforced": 0, "multihop": 0}
        t = time.perf_counter()
        for q in questions:
            if q.category == "abstention":
                continue
            rows = conn.execute(
                """
                SELECT tool, (1.0 + SUM(CASE WHEN success=1 THEN 1 ELSE 0 END)) / (2.0 + COUNT(*)) AS post
                FROM outcomes
                WHERE cue_key = ? AND tool IS NOT NULL
                GROUP BY tool
                ORDER BY post DESC
                LIMIT 5
                """,
                (q.cue_key,),
            ).fetchall()
            if any(row[0] == q.expected for row in rows):
                hits[q.category] += 1
        return hits, (time.perf_counter() - t) * 1000.0 / 30.0

    sh, s_ms = _eval_sphere()
    qh, q_ms = _eval_sqlite()
    print(f"sphere_memory | write_ms={sphere_write_ms:6.2f} | query_ms={s_ms:5.3f} | hit@5 dir={sh['direct']}/10 rw={sh['reinforced']}/10 mh={sh['multihop']}/10")
    print(f"sqlite_beta   | write_ms={sqlite_write_ms:6.2f} | query_ms={q_ms:5.3f} | hit@5 dir={qh['direct']}/10 rw={qh['reinforced']}/10 mh={qh['multihop']}/10")


def main() -> None:
    mem, _records, _texts, _questions = build_benchmark_dataset(seed=42)
    part_a_tamper(mem)
    part_b_sqlite()


if __name__ == "__main__":
    main()
