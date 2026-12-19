"""Experiment 007 MITRE sphere build + recall for CLI and live monitor."""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sphere_memory import SphereMemory, rad_to_urad
from sphere_memory.attack_coords import map_text

_EXP6_PATH = Path(__file__).resolve().parents[2] / "experiments" / "006_noisy_text_encoder.py"


def load_exp006() -> Any:
    spec = importlib.util.spec_from_file_location("exp006", _EXP6_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def angles_for(text: str, sector: str, exp006: Any) -> tuple[int, int]:
    hit = map_text(text)
    if hit is not None:
        return hit.theta_urad, hit.phi_urad
    return exp006._simhash_2d_angles(sector, text)


@dataclass
class MitreSphereBuilder:
    mem: SphereMemory
    exp006: Any
    node_text: dict[str, str] = field(default_factory=dict)
    node_tech: dict[str, str | None] = field(default_factory=dict)
    target_nid: dict[int, str] = field(default_factory=dict)
    node_tool: dict[str, str] = field(default_factory=dict)

    @property
    def templates(self) -> list[tuple[str, str, str, str, str]]:
        return self.exp006.TEMPLATES

    @property
    def negatives(self) -> list[tuple[str, str]]:
        return self.exp006.NEGATIVES

    def spawn_index(self, idx: int) -> str:
        sec, stored, _mild, _para, tool = self.templates[idx]
        is_mh = idx >= 35
        parent_text = stored
        child_text = f"remediation_node_{idx:02d} winning_tool={tool}" if is_mh else ""
        tm, pm = angles_for(parent_text, sec, self.exp006)
        nm = self.mem.spawn(
            theta_urad=tm,
            phi_urad=pm,
            kind="battle",
            payload=parent_text[:96],
            node_id=f"B{idx}",
        )
        self.node_text[nm.id] = parent_text
        hit = map_text(parent_text)
        self.node_tech[nm.id] = None if hit is None else hit.technique_id
        if not is_mh:
            self.target_nid[idx] = nm.id
            self.node_tool[nm.id] = tool
            return nm.id
        child = self.mem.split(
            nm.id,
            cue=child_text,
            dtheta_urad=rad_to_urad(0.25),
            dphi_urad=rad_to_urad(0.20),
            kind="finding",
        )
        if child is None:
            return nm.id
        self.mem.link(nm.id, child.id, kind="assoc", weight=1.2)
        self.target_nid[idx] = child.id
        self.node_tool[child.id] = tool
        self.node_text[child.id] = child_text
        self.node_tech[child.id] = self.node_tech[nm.id]
        return child.id

    def recall_mitre_hybrid(self, sec: str, qtext: str, *, top_k: int = 5) -> list[str]:
        hit = map_text(qtext)
        mem = self.mem
        if hit is None:
            qtoks = self.exp006._tokens(qtext, expand=True)
            act: dict[str, float] = {}
            for nid, text in self.node_text.items():
                ov = len(qtoks & self.exp006._tokens(text, expand=True))
                if ov >= 2:
                    act[nid] = (ov / max(1, len(qtoks))) / (1.0 + 0.1 * mem.radius(nid))
            spread = dict(act)
            for nid, e in act.items():
                for nbr, _k, w in mem.adj.get(nid, ()):
                    if nbr != "G0":
                        spread[nbr] = spread.get(nbr, 0.0) + e * 0.75 * w
            return [nid for nid, _ in sorted(spread.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]]
        qtoks = self.exp006._tokens(qtext, expand=True)
        act: dict[str, float] = {}
        for nid, tech in self.node_tech.items():
            if tech != hit.technique_id:
                continue
            ov = len(qtoks & self.exp006._tokens(self.node_text[nid], expand=True))
            act[nid] = (1.0 + ov) / (1.0 + 0.1 * mem.radius(nid))
        spread = dict(act)
        for nid, e in act.items():
            for nbr, _k, w in mem.adj.get(nid, ()):
                if nbr != "G0":
                    spread[nbr] = spread.get(nbr, 0.0) + e * 0.75 * w
        return [nid for nid, _ in sorted(spread.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]]

    def score_primary(self) -> dict[str, float | int | bool]:
        mild_ok = para_ok = mhm_ok = mhp_ok = abs_ok = 0
        for idx, (sec, _stored, mild, para, _tool) in enumerate(self.templates):
            want = self.target_nid[idx]
            if idx < 35:
                mild_ok += int(want in self.recall_mitre_hybrid(sec, mild))
                para_ok += int(want in self.recall_mitre_hybrid(sec, para))
            else:
                mhm_ok += int(want in self.recall_mitre_hybrid(sec, mild))
                mhp_ok += int(want in self.recall_mitre_hybrid(sec, para))
        for _sec, neg in self.negatives:
            rn = self.recall_mitre_hybrid(_sec, neg)
            if not any(self.node_tool.get(n) for n in rn):
                abs_ok += 1
        chain_ok, _msg = self.mem.verify_chain()
        row: dict[str, float | int | bool] = {
            "mild": mild_ok / 35 * 100,
            "para": para_ok / 35 * 100,
            "mh_m": mhm_ok / 15 * 100,
            "mh_p": mhp_ok / 15 * 100,
            "abs_ok": abs_ok,
            "fp": (10 - abs_ok) * 10.0,
            "chain_ok": chain_ok,
            "g1": para_ok / 35 * 100 >= 80.0,
            "g2": mhp_ok / 15 * 100 >= 80.0,
            "g3": (10 - abs_ok) == 0,
            "g4": mild_ok == 35 and mhm_ok == 15,
            "g5": chain_ok,
        }
        row["pass"] = bool(row["g1"] and row["g2"] and row["g3"] and row["g4"] and row["g5"])
        return row