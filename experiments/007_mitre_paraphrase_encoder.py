"""Experiment 007 — MITRE ATT&CK encoder + hybrid fallback (CPU, stdlib-only)."""

from __future__ import annotations

import importlib.util
import sqlite3
import time
from pathlib import Path

from sphere_memory import SphereMemory, rad_to_urad
from sphere_memory.attack_coords import map_text

_EXP6 = Path(__file__).with_name("006_noisy_text_encoder.py")
_SPEC = importlib.util.spec_from_file_location("exp006", _EXP6)
assert _SPEC is not None and _SPEC.loader is not None
exp006 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(exp006)

TEMPLATES = exp006.TEMPLATES
NEGATIVES = exp006.NEGATIVES


def _angles_for(text: str, sector: str) -> tuple[int, int]:
    hit = map_text(text)
    if hit is not None:
        return hit.theta_urad, hit.phi_urad
    return exp006._simhash_2d_angles(sector, text)


def main() -> None:
    mem_h = SphereMemory(radius_mode="log", radial_step=0.2, max_nodes=2000, max_depth=3)
    mem_m = SphereMemory(radius_mode="log", radial_step=0.2, max_nodes=2000, max_depth=3)

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE items (id TEXT PRIMARY KEY, sector TEXT, text TEXT, tool TEXT)")

    node_tool: dict[str, str] = {}
    node_text: dict[str, str] = {}
    node_tech: dict[str, str | None] = {}
    target_nid: dict[int, str] = {}

    for idx, (sec, stored, _mild, _para, tool) in enumerate(TEMPLATES):
        is_mh = idx >= 35
        parent_text = stored
        child_text = f"remediation_node_{idx:02d} winning_tool={tool}" if is_mh else ""
        ts, ps = exp006._simhash_2d_angles(sec, parent_text)
        tm, pm = _angles_for(parent_text, sec)

        nh = mem_h.spawn(theta_urad=ts, phi_urad=ps, kind="battle", payload=parent_text, node_id=f"B{idx}")
        nm = mem_m.spawn(theta_urad=tm, phi_urad=pm, kind="battle", payload=parent_text, node_id=f"B{idx}")
        node_text[nm.id] = parent_text
        hit = map_text(parent_text)
        node_tech[nm.id] = None if hit is None else hit.technique_id

        if not is_mh:
            target_nid[idx] = nm.id
            node_tool[nm.id] = tool
            conn.execute("INSERT INTO items VALUES (?, ?, ?, ?)", (nm.id, sec, parent_text, tool))
        else:
            conn.execute("INSERT INTO items VALUES (?, ?, ?, ?)", (nm.id, sec, parent_text, ""))
            for mem, parent in ((mem_h, nh), (mem_m, nm)):
                child = mem.split(
                    parent.id,
                    cue=child_text,
                    dtheta_urad=rad_to_urad(0.25),
                    dphi_urad=rad_to_urad(0.20),
                    kind="finding",
                )
                assert child is not None
                mem.link(parent.id, child.id, kind="assoc", weight=1.2)
                if mem is mem_m:
                    target_nid[idx] = child.id
                    node_tool[child.id] = tool
                    node_text[child.id] = child_text
                    node_tech[child.id] = node_tech[parent.id]
                    conn.execute("INSERT INTO items VALUES (?, ?, ?, ?)", (child.id, sec, child_text, tool))
    conn.commit()

    hybrid_target: dict[int, str] = {}
    for idx, (_sec, _stored, _mild, _para, _tool) in enumerate(TEMPLATES):
        if idx < 35:
            hybrid_target[idx] = f"B{idx}"
        else:
            kids = [dst for dst, kind, _w in mem_h.adj[f"B{idx}"] if kind == "assoc"]
            hybrid_target[idx] = kids[0]

    hybrid_tool: dict[str, str] = {}
    hybrid_flat: list[tuple[int, str, str, str, set[str]]] = []
    for idx, (sec, stored, _mild, _para, tool) in enumerate(TEMPLATES):
        if idx < 35:
            hybrid_tool[f"B{idx}"] = tool
            hybrid_flat.append((idx, f"B{idx}", sec, tool, exp006._tokens(stored, expand=True)))
        else:
            cid = hybrid_target[idx]
            hybrid_tool[cid] = tool
            hybrid_flat.append((idx, f"B{idx}", sec, "", exp006._tokens(stored, expand=True)))
            hybrid_flat.append(
                (1000 + idx, cid, sec, tool, exp006._tokens(f"remediation_node_{idx:02d} winning_tool={tool}", expand=True))
            )

    def recall_hybrid(sec: str, qtext: str, *, top_k: int = 5) -> list[str]:
        qtoks = exp006._tokens(qtext, expand=True)
        act: dict[str, float] = {}
        for _seq, nid, s, _tool, ftoks in hybrid_flat:
            if s != sec:
                continue
            ov = len(qtoks & ftoks)
            if ov >= 2:
                r = mem_h.radius(nid)
                act[nid] = (ov / max(1, len(qtoks))) / (1.0 + 0.1 * r)
        spread = dict(act)
        for nid, e in act.items():
            for nbr, _k, w in mem_h.adj.get(nid, ()):
                if nbr != "G0":
                    spread[nbr] = spread.get(nbr, 0.0) + e * 0.75 * w
        return [nid for nid, _ in sorted(spread.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]]

    def recall_mitre_only(_sec: str, qtext: str, *, top_k: int = 5) -> list[str]:
        hit = map_text(qtext)
        if hit is None:
            return []
        act: dict[str, float] = {}
        for nid, tech in node_tech.items():
            if tech == hit.technique_id:
                act[nid] = 1.0 / (1.0 + 0.1 * mem_m.radius(nid))
        spread = dict(act)
        for nid, e in list(act.items()):
            for nbr, _k, w in mem_m.adj.get(nid, ()):
                if nbr != "G0":
                    spread[nbr] = spread.get(nbr, 0.0) + e * 0.75 * w
        return [nid for nid, _ in sorted(spread.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]]

    def recall_mitre_hybrid(sec: str, qtext: str, *, top_k: int = 5) -> list[str]:
        hit = map_text(qtext)
        if hit is None:
            qtoks = exp006._tokens(qtext, expand=True)
            act: dict[str, float] = {}
            for nid, text in node_text.items():
                ov = len(qtoks & exp006._tokens(text, expand=True))
                if ov >= 2:
                    act[nid] = (ov / max(1, len(qtoks))) / (1.0 + 0.1 * mem_m.radius(nid))
            spread = dict(act)
            for nid, e in act.items():
                for nbr, _k, w in mem_m.adj.get(nid, ()):
                    if nbr != "G0":
                        spread[nbr] = spread.get(nbr, 0.0) + e * 0.75 * w
            return [nid for nid, _ in sorted(spread.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]]
        qtoks = exp006._tokens(qtext, expand=True)
        act: dict[str, float] = {}
        for nid, tech in node_tech.items():
            if tech != hit.technique_id:
                continue
            ov = len(qtoks & exp006._tokens(node_text[nid], expand=True))
            act[nid] = (1.0 + ov) / (1.0 + 0.1 * mem_m.radius(nid))
        spread = dict(act)
        for nid, e in act.items():
            for nbr, _k, w in mem_m.adj.get(nid, ()):
                if nbr != "G0":
                    spread[nbr] = spread.get(nbr, 0.0) + e * 0.75 * w
        return [nid for nid, _ in sorted(spread.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]]

    def recall_keyword(qtext: str, *, top_k: int = 5) -> list[str]:
        qtoks = exp006._tokens(qtext, expand=True)
        scored = []
        for seq, nid, _s, _tool, ftoks in hybrid_flat:
            ov = len(qtoks & ftoks)
            if ov >= 2:
                scored.append((ov, seq, nid))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        return [nid for _, _, nid in scored[:top_k]]

    def recall_sqlite(qtext: str) -> list[str]:
        rows = conn.execute("SELECT id FROM items WHERE text = ?", (qtext,)).fetchall()
        return [r[0] for r in rows]

    methods = [
        ("4_hybrid_tok_sphere", lambda s, q: recall_hybrid(s, q), hybrid_target, hybrid_tool),
        ("7_mitre_only", lambda s, q: recall_mitre_only(s, q), target_nid, node_tool),
        ("8_mitre_plus_hybrid", lambda s, q: recall_mitre_hybrid(s, q), target_nid, node_tool),
        ("5_keyword_recency", lambda s, q: recall_keyword(q), hybrid_target, hybrid_tool),
        ("6_sqlite_exact", lambda s, q: recall_sqlite(q), target_nid, node_tool),
    ]

    print("corpus=35 direct + 15 multi-hop + 10 negatives")
    print("scoring=exact target node hit@5")
    print(f"{'method':20s} | {'mild%':>5s} | {'para%':>5s} | {'mh_m%':>5s} | {'mh_p%':>5s} | {'abs_ok':>6s} | {'fp%':>5s} | {'q_ms':>5s}")
    print("-" * 78)

    primary = None
    primary_q_ms = 0.0
    for name, fn, targets, tools in methods:
        mild_ok = para_ok = mhm_ok = mhp_ok = abs_ok = 0
        t0 = time.perf_counter()
        calls = 0
        for idx, (sec, _stored, mild, para, _tool) in enumerate(TEMPLATES):
            want = targets[idx]
            rm = fn(sec, mild)
            rp = fn(sec, para)
            calls += 2
            if idx < 35:
                mild_ok += int(want in rm)
                para_ok += int(want in rp)
            else:
                mhm_ok += int(want in rm)
                mhp_ok += int(want in rp)
        for sec, neg in NEGATIVES:
            rn = fn(sec, neg)
            calls += 1
            if not any(tools.get(n) for n in rn):
                abs_ok += 1
        q_ms = (time.perf_counter() - t0) * 1000.0 / calls
        row = {
            "mild": mild_ok / 35 * 100,
            "para": para_ok / 35 * 100,
            "mh_m": mhm_ok / 15 * 100,
            "mh_p": mhp_ok / 15 * 100,
            "abs_ok": abs_ok,
            "fp": (10 - abs_ok) * 10.0,
            "q_ms": q_ms,
        }
        print(
            f"{name:20s} | {row['mild']:5.1f} | {row['para']:5.1f} | "
            f"{row['mh_m']:5.1f} | {row['mh_p']:5.1f} | "
            f"{abs_ok:2d}/10  | {row['fp']:5.1f} | {q_ms:5.3f}"
        )
        if name == "8_mitre_plus_hybrid":
            primary = row
            primary_q_ms = q_ms

    mapped_stored = mapped_mild = mapped_para = 0
    unmapped_para: list[str] = []
    for _sec, stored, mild, para, _tool in TEMPLATES:
        mapped_stored += int(map_text(stored) is not None)
        mapped_mild += int(map_text(mild) is not None)
        if map_text(para) is None:
            unmapped_para.append(para)
        else:
            mapped_para += 1
    print(
        f"mapped_stored={mapped_stored}/50 mapped_mild={mapped_mild}/50 "
        f"mapped_para={mapped_para}/50 unmapped_para={len(unmapped_para)}"
    )
    for text in unmapped_para:
        print(f"unmapped_para: {text}")

    assert primary is not None
    g1 = primary["para"] >= 80.0
    g2 = primary["mh_p"] >= 80.0
    g3 = primary["fp"] == 0.0
    g4 = primary["mild"] == 100.0 and primary["mh_m"] == 100.0
    chain_ok, chain_msg = mem_m.verify_chain()
    g5 = chain_ok
    print(f"G1 para%={primary['para']:.1f} {'PASS' if g1 else 'FAIL'}")
    print(f"G2 mh_p%={primary['mh_p']:.1f} {'PASS' if g2 else 'FAIL'}")
    print(f"G3 fp%={primary['fp']:.1f} {'PASS' if g3 else 'FAIL'}")
    print(f"G4 mild%={primary['mild']:.1f} mh_m%={primary['mh_m']:.1f} {'PASS' if g4 else 'FAIL'}")
    print(f"G5 chain={'PASS' if g5 else 'FAIL'} ({chain_msg})")
    print(f"G10 q_ms={primary_q_ms:.3f} {'OBSERVE' if primary_q_ms <= 25.0 else 'OVER_BUDGET'}")
    print(f"chain_ok={chain_ok}")
    print("EXPERIMENT_007 PASS" if (g1 and g2 and g3 and g4 and g5) else "EXPERIMENT_007 FAIL")

    mem_m.save_log(Path("var/007-sphere.jsonl"))


if __name__ == "__main__":
    main()