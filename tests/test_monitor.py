"""Contract tests for the loopback sphere monitor (G8, G9)."""

from __future__ import annotations

import pytest

from sphere_memory import SphereMemory, rad_to_urad
from sphere_memory.monitor import page_html, require_loopback, snapshot_from_memory


def test_monitor_snapshot_shape() -> None:
    mem = SphereMemory(radius_mode="log", radial_step=0.25)
    node = mem.spawn(theta_urad=rad_to_urad(1.0), phi_urad=rad_to_urad(1.5), payload="live")
    mem.reinforce(node.id, 0.5)
    mem.tick(4)
    snap = snapshot_from_memory(mem)
    for key in ("t_now", "max_r", "node_count", "edge_count", "chain_ok", "nodes"):
        assert key in snap
    assert snap["chain_ok"] is True
    live = next(n for n in snap["nodes"] if n["id"] == node.id)
    for key in ("id", "theta", "phi", "r", "x", "y", "z", "pull", "kind", "depth"):
        assert key in live
    assert live["r"] == mem.radius(node.id)
    assert live["pull"] == 0.5


def test_monitor_snapshot_cartesian() -> None:
    mem = SphereMemory(radius_mode="log", radial_step=0.25)
    node = mem.spawn(theta_urad=rad_to_urad(1.0), phi_urad=rad_to_urad(1.5), payload="live")
    mem.tick(4)
    snap = snapshot_from_memory(mem)
    live = next(n for n in snap["nodes"] if n["id"] == node.id)
    for key in ("x", "y", "z"):
        assert key in live
    x, y, z = mem.cartesian(node.id)
    assert live["x"] == x
    assert live["y"] == y
    assert live["z"] == z


def test_monitor_rejects_nonlocal_bind() -> None:
    with pytest.raises(SystemExit):
        require_loopback("0.0.0.0")
    require_loopback("127.0.0.1")


def test_monitor_page_is_3d_canvas() -> None:
    html = page_html()
    assert "<canvas" in html
    assert "mousedown" in html
    assert "wheel" in html
    assert "n.x" in html
    assert "n.y" in html
    assert "n.z" in html
    assert "max_r + 1.5" in html
    assert 'id="scrub"' in html
    assert "action:'scrub'" in html


def test_lab_timeline_scrub() -> None:
    from sphere_memory.sim_lab import LabController

    lab = LabController()
    lab.set_scene("s1", "a")
    lab.set_scene("s2", "b")
    lab.scrub_to(0)
    snap = lab.snapshot_payload()
    assert snap["scenario"] == "s1"
    assert snap["step"] == "a"
    assert snap["frame_count"] == 2
    assert snap["scrubbing"] is True
    lab.follow_live()
    snap_live = lab.snapshot_payload()
    assert snap_live["scenario"] == "s2"
    assert snap_live["live_follow"] is True
