"""Standalone stdlib-only expanding spherical memory backed by a SHA-256 hash chain."""

from .attack_coords import AttackHit, coords_for, map_text
from .core import (
    GENESIS_PREV_HASH,
    PHI_MAX_URAD,
    THETA_MAX_URAD,
    Edge,
    Node,
    SphereMemory,
    angular_distance_rad,
    payload_digest,
    rad_to_urad,
    urad_to_rad,
)

__all__ = [
    "AttackHit",
    "GENESIS_PREV_HASH",
    "PHI_MAX_URAD",
    "THETA_MAX_URAD",
    "Edge",
    "Node",
    "SphereMemory",
    "angular_distance_rad",
    "coords_for",
    "map_text",
    "payload_digest",
    "rad_to_urad",
    "urad_to_rad",
]