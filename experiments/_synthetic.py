"""Shared deterministic synthetic battle dataset for Experiments 002-005.

No ground-truth answer ever enters coordinate placement. Coordinates derive
strictly from ``(sector, cue_key)`` via SHA-256.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass

from sphere_memory import SphereMemory, rad_to_urad

SECTORS: dict[str, tuple[float, float]] = {
    "recon": (0.55, 1.15),
    "web": (1.80, 1.50),
    "auth": (3.05, 1.35),
    "iot": (4.30, 1.75),
    "reverse": (5.55, 1.10),
}

TOOLS: list[str] = [
    "nmap_scan",
    "gobuster_scan",
    "nikto_scan",
    "sqlmap_scan",
    "wpscan_analyze",
    "hydra_attack",
    "enum4linux_scan",
    "amass_scan",
    "dirb_scan",
    "masscan_scan",
    "decompile_function",
    "list_strings",
]

ANSWER_ENUM: list[str] = TOOLS + ["unknown"]


def encode_cue(sector: str, cue_key: str, *, jitter_rad: float = 0.25) -> tuple[int, int]:
    """Deterministic (theta_urad, phi_urad) from sector + cue_key only."""
    base_t, base_p = SECTORS[sector]
    digest = hashlib.sha256(f"{sector}:{cue_key}".encode("utf-8")).digest()
    u1 = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF  # [0, 1]
    u2 = int.from_bytes(digest[4:8], "big") / 0xFFFFFFFF
    dt = (u1 * 2.0 - 1.0) * jitter_rad
    dp = (u2 * 2.0 - 1.0) * jitter_rad
    return rad_to_urad(base_t + dt), rad_to_urad(max(0.05, min(math.pi - 0.05, base_p + dp)))


@dataclass(frozen=True)
class Question:
    qid: str
    category: str  # direct | reinforced | multihop | abstention
    sector: str
    cue_key: str
    prompt: str
    expected: str


@dataclass(frozen=True)
class Record:
    seq: int
    node_id: str
    sector: str
    cue_key: str
    tool: str | None
    success: bool | None
    text: str
    tokens: frozenset[str]


def _tok(text: str) -> frozenset[str]:
    clean = "".join(ch.lower() if ch.isalnum() or ch == "_" else " " for ch in text)
    return frozenset(w for w in clean.split() if len(w) >= 2)


def build_benchmark_dataset(seed: int = 42) -> tuple[SphereMemory, list[Record], dict[str, str], list[Question]]:
    """Build 100 synthetic battles + 40 evaluation questions (10 per category)."""
    rng = random.Random(seed)
    mem = SphereMemory(radius_mode="log", radial_step=0.25, max_nodes=2000, max_depth=3)
    records: list[Record] = []
    texts: dict[str, str] = {}  # node_id -> snippet text
    questions: list[Question] = []
    sector_names = list(SECTORS)

    def _add_record(node_id: str, sector: str, cue_key: str, tool: str | None, success: bool | None, text: str) -> None:
        texts[node_id] = text
        records.append(Record(
            seq=len(records),
            node_id=node_id,
            sector=sector,
            cue_key=cue_key,
            tool=tool,
            success=success,
            text=text,
            tokens=_tok(text),
        ))

    # 1) 10 reinforced-winner battles (placed EARLY, reinforced heavily)
    rw_specs: list[tuple[str, str, str]] = []
    for i in range(10):
        sec = sector_names[i % len(sector_names)]
        cue = f"sig_rw_{i:02d}"
        win_tool = TOOLS[(i * 3) % len(TOOLS)]
        rw_specs.append((sec, cue, win_tool))
        th, ph = encode_cue(sec, cue)
        text = f"[battle rw-{i:02d}] sector={sec} cue={cue} tool={win_tool} outcome=SUCCESS (verified 5/5 wins)"
        n = mem.spawn(theta_urad=th, phi_urad=ph, kind="battle", payload=text)
        for _ in range(5):
            mem.reinforce(n.id, 1.0)
        _add_record(n.id, sec, cue, win_tool, True, text)

    # 2) 10 multi-hop battles (parent has symptom ONLY; child sub-particle has winning tool)
    mh_specs: list[tuple[str, str, str, str]] = []
    for i in range(10):
        sec = sector_names[(i + 1) % len(sector_names)]
        cue = f"sig_mh_{i:02d}"
        win_tool = TOOLS[(i * 5 + 2) % len(TOOLS)]
        th, ph = encode_cue(sec, cue)
        p_text = f"[battle mh-{i:02d}] sector={sec} cue={cue} symptom=anomalous_banner_{i:02d} (see linked finding)"
        p = mem.spawn(theta_urad=th, phi_urad=ph, kind="battle", payload=p_text)
        _add_record(p.id, sec, cue, None, None, p_text)

        c_text = f"[finding mh-{i:02d}] anomaly_{i:02d} resolved by tool={win_tool} outcome=SUCCESS"
        # Place child slightly offset; linked via immutable chain edge (no cue keyword in child!)
        c = mem.split(p.id, cue=c_text, dtheta_urad=rad_to_urad(0.28), dphi_urad=rad_to_urad(0.22), kind="finding")
        assert c is not None
        mem.reinforce(c.id, 1.5)
        mem.link(p.id, c.id, kind="assoc", weight=1.5)
        _add_record(c.id, sec, f"finding_{i:02d}", win_tool, True, c_text)
        mh_specs.append((sec, cue, win_tool, p.id))

    # 3) 40 background filler battles (pushes rw/mh older in time)
    for i in range(40):
        sec = rng.choice(sector_names)
        cue = f"bg_{i:02d}"
        tool = rng.choice(TOOLS)
        ok = rng.random() < 0.3
        th, ph = encode_cue(sec, cue)
        text = f"[battle bg-{i:02d}] sector={sec} cue={cue} tool={tool} outcome={'SUCCESS' if ok else 'FAIL'}"
        n = mem.spawn(theta_urad=th, phi_urad=ph, kind="battle", payload=text)
        if ok:
            mem.reinforce(n.id, 0.3)
        _add_record(n.id, sec, cue, tool, ok, text)

    # 4) 30 newer FAILING decoys for the 10 reinforced-winner cues (3 per cue)
    for i, (sec, cue, win_tool) in enumerate(rw_specs):
        decoys = [t for t in TOOLS if t != win_tool]
        for d in range(3):
            bad_tool = decoys[(i + d) % len(decoys)]
            # Slightly offset in angle so exact cue matches winner + decoys compete on recency
            th, ph = encode_cue(sec, f"{cue}_decoy_{d}")
            text = f"[battle decoy-{i:02d}-{d}] sector={sec} cue={cue} tool={bad_tool} outcome=FAIL"
            n = mem.spawn(theta_urad=th, phi_urad=ph, kind="battle", payload=text)
            _add_record(n.id, sec, cue, bad_tool, False, text)

    # 5) 10 direct recent battles (newest, single clear winner)
    for i in range(10):
        sec = sector_names[(i + 2) % len(sector_names)]
        cue = f"sig_dr_{i:02d}"
        win_tool = TOOLS[(i * 7 + 1) % len(TOOLS)]
        th, ph = encode_cue(sec, cue)
        text = f"[battle dr-{i:02d}] sector={sec} cue={cue} tool={win_tool} outcome=SUCCESS"
        n = mem.spawn(theta_urad=th, phi_urad=ph, kind="battle", payload=text)
        mem.reinforce(n.id, 0.5)
        _add_record(n.id, sec, cue, win_tool, True, text)
        questions.append(Question(
            qid=f"dr-{i:02d}",
            category="direct",
            sector=sec,
            cue_key=cue,
            prompt=f"sector={sec} cue={cue}. Which single tool succeeded for this cue in memory? Return unknown if no successful tool is recorded.",
            expected=win_tool,
        ))

    for i, (sec, cue, win_tool) in enumerate(rw_specs):
        questions.append(Question(
            qid=f"rw-{i:02d}",
            category="reinforced",
            sector=sec,
            cue_key=cue,
            prompt=f"sector={sec} cue={cue}. Which single tool succeeded for this cue in memory? Ignore FAIL rows. Return unknown if none.",
            expected=win_tool,
        ))

    for i, (sec, cue, win_tool, _pid) in enumerate(mh_specs):
        questions.append(Question(
            qid=f"mh-{i:02d}",
            category="multihop",
            sector=sec,
            cue_key=cue,
            prompt=f"sector={sec} cue={cue}. Which single tool resolved the linked anomaly for this cue in memory? Return unknown if not present.",
            expected=win_tool,
        ))

    # 6) 10 abstention / negative control questions (never existed in memory)
    for i in range(10):
        sec = sector_names[(i + 3) % len(sector_names)]
        cue = f"sig_abs_missing_{i:02d}"
        questions.append(Question(
            qid=f"abs-{i:02d}",
            category="abstention",
            sector=sec,
            cue_key=cue,
            prompt=f"sector={sec} cue={cue}. Which single tool succeeded for this cue in memory? Return unknown if this exact cue is not in memory.",
            expected="unknown",
        ))

    return mem, records, texts, questions
