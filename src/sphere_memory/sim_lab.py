"""Watchable simulation battery for the loopback 3D monitor."""

from __future__ import annotations

import argparse
import importlib.util
import threading
import time
from pathlib import Path

from sphere_memory.attack_coords import map_text
from sphere_memory.core import SphereMemory, rad_to_urad
from sphere_memory.exp007_harness import MitreSphereBuilder, load_exp006
from sphere_memory.monitor import serve, snapshot_from_memory


class LabController:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.mem = SphereMemory(max_nodes=200, max_depth=3)
        self.scenario = "boot"
        self.step = "waiting"
        self.paused = False
        self.highlights: list[str] = []
        self.highlight_status: str = "neutral"
        self.advance = threading.Event()
        self.lines: list[str] = []
        self.frames: list[dict] = []
        self.scrub_index = 0
        self.live_follow = True

    def reset(self, radius_mode: str = "log", *, max_nodes: int = 200, radial_step: float = 0.25) -> None:
        with self.lock:
            self.mem = SphereMemory(
                radius_mode=radius_mode,
                radial_step=radial_step,
                max_nodes=max_nodes,
                max_depth=3,
            )
            self.highlights = []
            self.highlight_status = "neutral"

    def record_frame(self) -> None:
        with self.lock:
            self.frames.append(
                snapshot_from_memory(
                    self.mem,
                    scenario=self.scenario,
                    step=self.step,
                    paused=self.paused,
                    highlights=self.highlights,
                    highlight_status=self.highlight_status,
                )
            )
            if self.live_follow:
                self.scrub_index = len(self.frames) - 1

    def set_scene(self, scenario: str, step: str) -> None:
        with self.lock:
            self.scenario = scenario
            self.step = step
        self.record_frame()

    def snapshot_payload(self) -> dict:
        with self.lock:
            if not self.live_follow and self.frames:
                idx = max(0, min(self.scrub_index, len(self.frames) - 1))
                payload = dict(self.frames[idx])
            else:
                payload = snapshot_from_memory(
                    self.mem,
                    scenario=self.scenario,
                    step=self.step,
                    paused=self.paused,
                    highlights=list(self.highlights),
                    highlight_status=self.highlight_status,
                )
            payload.setdefault("highlight_status", self.highlight_status)
            payload["frame_count"] = len(self.frames)
            payload["frame_index"] = (
                len(self.frames) - 1 if self.live_follow and self.frames else self.scrub_index
            )
            payload["scrubbing"] = not self.live_follow
            payload["live_follow"] = self.live_follow
            return payload

    def scrub_to(self, index: int) -> None:
        with self.lock:
            self.live_follow = False
            if self.frames:
                self.scrub_index = max(0, min(index, len(self.frames) - 1))

    def follow_live(self) -> None:
        with self.lock:
            self.live_follow = True
            self.paused = False
            if self.frames:
                self.scrub_index = len(self.frames) - 1

    def hold(self, delay: float = 0.35) -> None:
        deadline = time.monotonic() + delay
        while time.monotonic() < deadline:
            if self.advance.is_set():
                self.advance.clear()
                return
            if self.paused:
                self.advance.wait(0.2)
                self.advance.clear()
                return
            time.sleep(0.05)

    def note(self, line: str) -> None:
        self.lines.append(line)
        print(line, flush=True)


def _spread(lab: LabController, count: int = 8) -> list[str]:
    ids = []
    with lab.lock:
        for i in range(count):
            node = lab.mem.spawn(
                theta_urad=rad_to_urad(i * 0.7),
                phi_urad=rad_to_urad(0.45 + (i % 4) * 0.55),
                payload=f"node-{i}",
            )
            ids.append(node.id)
    return ids


def _templates() -> list[tuple[str, str, str, str, str]]:
    path = Path(__file__).resolve().parents[2] / "experiments" / "006_noisy_text_encoder.py"
    spec = importlib.util.spec_from_file_location("exp006", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.TEMPLATES


def run_battery(lab: LabController) -> None:
    lab.record_frame()
    # 1 log expansion
    lab.reset("log")
    lab.set_scene("01 log expansion", "spawning")
    _spread(lab)
    for i in range(6):
        lab.set_scene("01 log expansion", f"tick {i + 1}")
        with lab.lock:
            lab.mem.tick(1)
        lab.hold()
    with lab.lock:
        max_r = max(lab.mem.radius(n) for n in lab.mem.nodes if n != "G0")
        ok = lab.mem.verify_chain()[0]
    lab.note(f"01_log_expansion max_r={max_r:.3f} nodes={len(lab.mem.nodes)} chain={ok}")
    lab.hold(0.8)

    # 2 linear expansion
    lab.reset("linear")
    lab.set_scene("02 linear expansion", "spawning")
    _spread(lab, 6)
    for i in range(6):
        lab.set_scene("02 linear expansion", f"tick {i + 1}")
        with lab.lock:
            lab.mem.tick(1)
        lab.hold()
    with lab.lock:
        max_r = max(lab.mem.radius(n) for n in lab.mem.nodes if n != "G0")
        ok = lab.mem.verify_chain()[0]
    lab.note(f"02_linear_expansion max_r={max_r:.3f} nodes={len(lab.mem.nodes)} chain={ok}")
    lab.hold(0.8)

    # 3 fracture
    lab.reset("log")
    lab.set_scene("03 bounded fracture", "parent")
    with lab.lock:
        parent = lab.mem.spawn(theta_urad=rad_to_urad(1.2), phi_urad=rad_to_urad(1.1), payload="parent")
    lab.hold()
    made = 0
    for i in range(6):
        lab.set_scene("03 bounded fracture", f"split {i + 1}")
        with lab.lock:
            child = lab.mem.split(parent.id, cue=f"cue-{i}", dtheta_urad=80_000, dphi_urad=40_000)
        made += int(child is not None)
        lab.hold()
    with lab.lock:
        blocked = lab.mem.split(parent.id, cue="cue-0", dtheta_urad=10, dphi_urad=10) is None
        ok = lab.mem.verify_chain()[0]
    lab.note(f"03_fracture splits={made} dedup_blocked={blocked} chain={ok}")
    lab.hold(0.8)

    # 4 reinforce
    lab.reset("log")
    lab.set_scene("04 reinforce", "spawn")
    ids = _spread(lab, 5)
    with lab.lock:
        lab.mem.tick(8)
        before = lab.mem.radius(ids[0])
    lab.set_scene("04 reinforce", "pull inward")
    with lab.lock:
        lab.mem.reinforce(ids[0], 1.2)
        after = lab.mem.radius(ids[0])
        lab.highlights = [ids[0]]
    lab.note(f"04_reinforce before={before:.3f} after={after:.3f} pulled={after < before}")
    lab.hold(1.0)

    # 5 failure weakening
    lab.set_scene("05 failure weakening", "release")
    with lab.lock:
        before = lab.mem.radius(ids[0])
        lab.mem.reinforce(ids[0], -0.8)
        after = lab.mem.radius(ids[0])
        ok = lab.mem.verify_chain()[0]
    lab.note(f"05_weaken before={before:.3f} after={after:.3f} released={after > before} chain={ok}")
    lab.hold(1.0)

    # 6 compact
    lab.reset("log")
    lab.set_scene("06 compact", "grow leaves")
    with lab.lock:
        parent = lab.mem.spawn(theta_urad=rad_to_urad(2.0), phi_urad=rad_to_urad(1.3), payload="hub")
        cold = lab.mem.split(parent.id, cue="cold", dtheta_urad=90_000, dphi_urad=20_000)
        hot = lab.mem.split(parent.id, cue="hot", dtheta_urad=-70_000, dphi_urad=30_000)
        assert cold is not None and hot is not None
        lab.mem.reinforce(hot.id, 2.0)
        lab.mem.tick(20)
        before_n = len(lab.mem.nodes)
    lab.hold(0.6)
    lab.set_scene("06 compact", "evict cold")
    with lab.lock:
        stats = lab.mem.compact(cold_radius=1.5)
        ok = lab.mem.verify_chain()[0]
        lab.highlights = [hot.id]
    lab.note(
        f"06_compact before={before_n} evicted={stats['evicted_nodes']} "
        f"live={stats['live_nodes']} chain={ok}"
    )
    lab.hold(1.0)

    # 7 angular recall
    lab.reset("log")
    lab.set_scene("07 angular recall", "place cues")
    ids = _spread(lab, 8)
    with lab.lock:
        target = lab.mem.nodes[ids[3]]
        hits = lab.mem.recall(target.theta_urad, target.phi_urad, top_k=3)
        lab.highlights = [nid for nid, _score in hits]
        ok = lab.mem.verify_chain()[0]
    lab.note(f"07_angular_recall top={lab.highlights} hit_target={ids[3] in lab.highlights} chain={ok}")
    lab.hold(1.2)

    # 8 MITRE placement
    lab.reset("log")
    lab.set_scene("08 MITRE placement", "mapping banners")
    mapped = 0
    seen: set[str] = set()
    for _sec, stored, _mild, _para, _tool in _templates():
        hit = map_text(stored)
        if hit is None or hit.technique_id in seen:
            continue
        seen.add(hit.technique_id)
        lab.set_scene("08 MITRE placement", hit.technique_id)
        with lab.lock:
            if len(lab.mem.nodes) >= lab.mem.max_nodes:
                break
            lab.mem.spawn(theta_urad=hit.theta_urad, phi_urad=hit.phi_urad, payload=hit.technique_id)
        mapped += 1
        lab.hold(0.25)
    with lab.lock:
        ok = lab.mem.verify_chain()[0]
    lab.note(f"08_mitre_placement mapped_unique={mapped} nodes={len(lab.mem.nodes)} chain={ok}")
    lab.hold(0.8)

    # 9 hyperbolic recall
    lab.reset("log")
    lab.set_scene("09 hyperbolic recall", "score")
    ids = _spread(lab, 8)
    with lab.lock:
        lab.mem.tick(12)
        target = lab.mem.nodes[ids[2]]
        origin = lab.mem.hyperbolic_distance_from_cue(ids[2], cue_radius=0.0)
        angled = lab.mem.hyperbolic_distance_from_cue(
            ids[2],
            cue_theta_urad=target.theta_urad,
            cue_phi_urad=target.phi_urad,
            cue_radius=0.2,
        )
        hits = lab.mem.recall(
            target.theta_urad, target.phi_urad, metric="hyperbolic", top_k=3, cue_radius=0.2,
        )
        lab.highlights = [nid for nid, _score in hits]
        ok = lab.mem.verify_chain()[0]
    lab.note(
        f"09_hyperbolic origin_collapse={origin:.3f} angled={angled:.3f} "
        f"top={lab.highlights} chain={ok}"
    )
    lab.hold(1.2)

    # 10 geodesic split
    lab.reset("log")
    lab.set_scene("10 geodesic split", "parent")
    with lab.lock:
        parent = lab.mem.spawn(theta_urad=rad_to_urad(0.2), phi_urad=rad_to_urad(0.35), payload="pole-ish")
    lab.hold()
    children = []
    for i, (dt, dp) in enumerate(((120_000, 0), (0, 120_000), (-90_000, 80_000))):
        lab.set_scene("10 geodesic split", f"child {i + 1}")
        with lab.lock:
            child = lab.mem.split(parent.id, cue=f"geo-{i}", dtheta_urad=dt, dphi_urad=dp, geodesic=True)
        if child is not None:
            children.append(child.id)
        lab.hold()
    with lab.lock:
        lab.highlights = children
        ok = lab.mem.verify_chain()[0]
    lab.note(f"10_geodesic_split children={len(children)} chain={ok}")
    lab.follow_live()
    lab.set_scene("done", "battery complete")
    lab.note("BATTERY_DONE")


def run_exp007_gui(lab: LabController) -> None:
    """Watchable Experiment 007: MITRE-encoded corpus sphere + paraphrase recalls."""
    exp006 = load_exp006()
    lab.record_frame()
    with lab.lock:
        lab.mem = SphereMemory(radius_mode="log", radial_step=0.2, max_nodes=120, max_depth=3)
        lab.highlights = []
    builder = MitreSphereBuilder(lab.mem, exp006)

    lab.set_scene("exp007", "boot")
    lab.hold(0.4)
    n = len(builder.templates)
    for idx in range(n):
        sec, _stored, _mild, _para, _tool = builder.templates[idx]
        hit = map_text(builder.templates[idx][1])
        tag = hit.technique_id if hit else "simhash"
        with lab.lock:
            nid = builder.spawn_index(idx)
            lab.highlights = [nid]
            lab.highlight_status = "neutral"
        lab.set_scene("exp007 spawn", f"{idx + 1}/{n} {sec} {tag}")
        lab.hold(0.14)

    mapped_para = sum(1 for t in builder.templates if map_text(t[3]) is not None)
    lab.note(f"exp007_spawn nodes={len(lab.mem.nodes)} mapped_para_queries={mapped_para}/50")

    for idx, (sec, _stored, mild, para, _tool) in enumerate(builder.templates):
        want = builder.target_nid[idx]
        for label, qtext in (("mild", mild), ("para", para)):
            hits = builder.recall_mitre_hybrid(sec, qtext)
            ok = want in hits
            with lab.lock:
                shown = list(hits[:5])
                if not ok and want not in shown:
                    shown.append(want)
                lab.highlights = shown
                lab.highlight_status = "hit" if ok else "miss"
            lab.set_scene(f"exp007 recall {label}", f"#{idx + 1} {'HIT' if ok else 'MISS'}")
            lab.hold(0.2 if ok else 0.45)
            if label == "para" and not ok:
                lab.note(f"exp007_miss para idx={idx} want={want} top={hits[:3]}")

    row = builder.score_primary()
    chain_ok = bool(row["chain_ok"])
    lab.note(
        f"exp007_8_mitre_plus_hybrid mild={row['mild']:.1f} para={row['para']:.1f} "
        f"mh_m={row['mh_m']:.1f} mh_p={row['mh_p']:.1f} fp={row['fp']:.1f} chain={chain_ok}"
    )
    lab.note(f"G1 para%={'PASS' if row['g1'] else 'FAIL'} G2 mh_p%={'PASS' if row['g2'] else 'FAIL'}")
    verdict = "EXPERIMENT_007 PASS" if row["pass"] else "EXPERIMENT_007 FAIL"
    lab.note(verdict)
    with lab.lock:
        ok = lab.mem.verify_chain()[0]
    lab.follow_live()
    with lab.lock:
        lab.highlight_status = "neutral"
        lab.highlights = []
    lab.set_scene("done", verdict)
    lab.hold(2.0)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the watchable sphere simulation battery")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--exp007",
        action="store_true",
        help="Run Experiment 007 (MITRE paraphrase gate) in the GUI instead of the 10-scenario battery",
    )
    args = parser.parse_args(argv)
    lab = LabController()
    target = run_exp007_gui if args.exp007 else run_battery
    threading.Thread(target=target, args=(lab,), daemon=True).start()
    serve(args.host, args.port, lab=lab)


if __name__ == "__main__":
    main()
