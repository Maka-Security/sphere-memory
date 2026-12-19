"""Contract tests for the public ATT&CK coordinate encoder (G6, G7)."""

from __future__ import annotations

import pytest

from sphere_memory.attack_coords import coords_for, map_text
from sphere_memory.core import THETA_MAX_URAD


def test_attack_coords_stable() -> None:
    a = coords_for("T1046")
    b = coords_for("T1046")
    assert a == b
    recon = coords_for("T1595.001")
    discovery = coords_for("T1046")
    assert recon[0] != discovery[0]


def test_map_text_unknown_none() -> None:
    assert map_text("") is None
    assert map_text("quantum blockchain toaster firmware 9999") is None
    assert map_text("elf main calls strcmp against flag string") is None


def test_map_text_paraphrase_pair() -> None:
    stored = map_text("large /16 subnet tcp syn sweep high rate")
    para = map_text("fast port discovery across wide ip range")
    assert stored is not None and para is not None
    assert stored.technique_id == para.technique_id
    assert stored.technique_id in {"T1595.001", "T1046"}
    assert coords_for(stored.technique_id) == (stored.theta_urad, stored.phi_urad)


def test_tactic_slots_leave_a_gap_before_wrap() -> None:
    discovery = coords_for("T1046")[0]
    expected = int(round(8 * THETA_MAX_URAD / 15)) % THETA_MAX_URAD
    old = int(round(8 * THETA_MAX_URAD / 14)) % THETA_MAX_URAD
    assert discovery == expected
    assert discovery != old
    recon = coords_for("T1595.001")
    sibling = coords_for("T1595.002")
    assert recon[0] == sibling[0]
    assert recon[1] != sibling[1]


def test_coords_for_unknown_raises() -> None:
    with pytest.raises(KeyError):
        coords_for("T0000")