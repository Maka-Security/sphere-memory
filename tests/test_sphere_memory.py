"""Unit tests for sphere_memory.core (stdlib-only)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from sphere_memory import SphereMemory, rad_to_urad


def test_genesis_starts_at_origin_and_verifies() -> None:
    mem = SphereMemory()
    assert mem.t_now == 0
    assert "G0" in mem.nodes
    assert mem.radius("G0") == 0.0
    ok, msg = mem.verify_chain()
    assert ok, msg


def test_linear_vs_log_radius_expansion_and_reinforce() -> None:
    lin = SphereMemory(radius_mode="linear", radial_step=1.0)
    logm = SphereMemory(radius_mode="log", radial_step=1.0)
    n_lin = lin.spawn(theta_urad=100, phi_urad=200, payload="a")
    n_log = logm.spawn(theta_urad=100, phi_urad=200, payload="a")

    lin.tick(100)
    logm.tick(100)
    assert math.isclose(lin.radius(n_lin.id), 100.0)
    assert math.isclose(logm.radius(n_log.id), math.log1p(100.0))
    assert logm.radius(n_log.id) < lin.radius(n_lin.id)

    # Reinforce pulls node inward without altering birth entry_hash
    before_hash = logm.nodes[n_log.id].entry_hash
    r_before = logm.radius(n_log.id)
    logm.reinforce(n_log.id, 1.5)
    assert logm.radius(n_log.id) < r_before
    assert logm.nodes[n_log.id].entry_hash == before_hash
    assert logm.verify_chain()[0]


def test_split_deduplicates_cue_and_respects_caps() -> None:
    mem = SphereMemory(max_nodes=5, max_depth=2)
    p = mem.spawn(theta_urad=1000, phi_urad=1000, payload="host-1")  # depth 1
    c1 = mem.split(p.id, cue="port-80", dtheta_urad=50, dphi_urad=50)  # depth 2
    assert c1 is not None
    # Same cue under same parent does not split again
    assert mem.split(p.id, cue="port-80", dtheta_urad=50, dphi_urad=50) is None
    # Depth cap prevents splitting depth-2 node
    assert mem.split(c1.id, cue="path-admin", dtheta_urad=10, dphi_urad=10) is None
    # Node cap (G0 + p + c1 = 3; add 2 more distinct cues -> 5)
    assert mem.split(p.id, cue="port-443", dtheta_urad=60, dphi_urad=10) is not None
    assert mem.split(p.id, cue="port-22", dtheta_urad=70, dphi_urad=20) is not None
    assert len(mem.nodes) == 5
    # Cap reached -> returns None instead of exploding
    assert mem.split(p.id, cue="port-8080", dtheta_urad=80, dphi_urad=30) is None
    with pytest.raises(OverflowError):
        mem.spawn(theta_urad=2000, phi_urad=2000, payload="overflow")


def test_save_load_roundtrip_and_tamper_detection(tmp_path: Path) -> None:
    mem = SphereMemory(radius_mode="log", radial_step=0.5)
    a = mem.spawn(theta_urad=rad_to_urad(1.0), phi_urad=rad_to_urad(1.5), payload="battle-1")
    b = mem.spawn(theta_urad=rad_to_urad(1.1), phi_urad=rad_to_urad(1.5), payload="battle-2")
    mem.link(a.id, b.id, kind="assoc", weight=0.8)
    mem.reinforce(a.id, 0.4)

    log_path = tmp_path / "chain.jsonl"
    mem.save_log(log_path)

    loaded = SphereMemory.load_log(log_path)
    assert loaded.head_hash == mem.head_hash
    assert loaded.t_now == mem.t_now
    assert set(loaded.nodes) == set(mem.nodes)
    assert math.isclose(loaded.radius(a.id), mem.radius(a.id))
    assert loaded.verify_chain()[0]

    # Tamper with a stored angle in entry 1 -> load_log must reject it
    lines = log_path.read_text(encoding="utf-8").splitlines()
    tampered = json.loads(lines[1])
    tampered["body"]["theta_urad"] += 1
    lines[1] = json.dumps(tampered)
    bad_path = tmp_path / "tampered.jsonl"
    bad_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="tampered"):
        SphereMemory.load_log(bad_path)


def test_compact_evicts_cold_leaves_and_rehydrates_from_log(tmp_path: Path) -> None:
    mem = SphereMemory(radius_mode="log", radial_step=1.0)
    p = mem.spawn(theta_urad=1000, phi_urad=1000, payload="parent")
    cold = mem.split(p.id, cue="cold-leaf", dtheta_urad=10, dphi_urad=10)
    hot = mem.split(p.id, cue="hot-leaf", dtheta_urad=20, dphi_urad=10)
    assert cold is not None and hot is not None
    mem.reinforce(hot.id, 3.0)
    mem.tick(50)  # ln(51) ~ 3.93

    stats = mem.compact(cold_radius=2.5, max_pull=0.0)
    assert stats["evicted_nodes"] == 1
    assert cold.id not in mem.nodes
    assert hot.id in mem.nodes
    assert p.id in mem.nodes
    assert mem.verify_chain()[0]

    log_path = tmp_path / "full.jsonl"
    mem.save_log(log_path)
    restored = SphereMemory.load_log(log_path)
    assert cold.id in restored.nodes
    assert len(restored.nodes) == 4


def test_hyperbolic_origin_cue_collapses_to_radius() -> None:
    mem = SphereMemory(radius_mode="log", radial_step=1.0)
    near = mem.spawn(theta_urad=rad_to_urad(0.2), phi_urad=rad_to_urad(1.2), payload="near")
    far = mem.spawn(theta_urad=rad_to_urad(2.4), phi_urad=rad_to_urad(1.2), payload="far")
    mem.tick(8)
    d_near = mem.hyperbolic_distance_from_cue(near.id, cue_radius=0.0)
    d_far = mem.hyperbolic_distance_from_cue(far.id, cue_radius=0.0)
    assert math.isclose(d_near, mem.radius(near.id), abs_tol=1e-9)
    assert math.isclose(d_far, mem.radius(far.id), abs_tol=1e-9)


def test_hyperbolic_offset_cue_uses_angle() -> None:
    mem = SphereMemory(radius_mode="log", radial_step=1.0)
    aligned = mem.spawn(theta_urad=rad_to_urad(1.0), phi_urad=rad_to_urad(1.2), payload="aligned")
    offset = mem.spawn(theta_urad=rad_to_urad(2.2), phi_urad=rad_to_urad(1.2), payload="offset")
    mem.tick(40)
    d_aligned = mem.hyperbolic_distance_from_cue(
        aligned.id, cue_theta_urad=aligned.theta_urad, cue_phi_urad=aligned.phi_urad, cue_radius=0.2,
    )
    d_offset = mem.hyperbolic_distance_from_cue(
        offset.id, cue_theta_urad=aligned.theta_urad, cue_phi_urad=aligned.phi_urad, cue_radius=0.2,
    )
    assert d_aligned < d_offset
    top = mem.recall(aligned.theta_urad, aligned.phi_urad, metric="hyperbolic", top_k=1, cue_radius=0.2)
    assert top[0][0] == aligned.id


def test_geodesic_split_keeps_requested_step() -> None:
    mem = SphereMemory(max_depth=2)
    parent = mem.spawn(theta_urad=rad_to_urad(1.0), phi_urad=rad_to_urad(1.2), payload="parent")
    child = mem.split(parent.id, cue="child", dtheta_urad=rad_to_urad(0.4), dphi_urad=0, geodesic=True)
    assert child is not None
    from sphere_memory import angular_distance_rad
    ang = angular_distance_rad(parent.theta_urad, parent.phi_urad, child.theta_urad, child.phi_urad)
    assert math.isclose(ang, 0.4, abs_tol=0.02)


def test_sharp_kernel_exact_cue_beats_reinforced_neighbor() -> None:
    mem = SphereMemory(radius_mode="log", radial_step=0.25)
    hub = mem.spawn(theta_urad=rad_to_urad(1.0), phi_urad=rad_to_urad(1.5), payload="old-hub")
    mem.reinforce(hub.id, 5.0)
    mem.split(hub.id, cue="child-a", dtheta_urad=5000, dphi_urad=5000)
    mem.tick(50)
    # New unrelated cue ~0.25 rad away in the same sector
    fresh = mem.spawn(theta_urad=rad_to_urad(1.25), phi_urad=rad_to_urad(1.5), payload="fresh-cue")
    top = mem.recall(fresh.theta_urad, fresh.phi_urad, top_k=1)
    assert top and top[0][0] == fresh.id


