"""Core expanding spherical memory engine (Python 3.11+ stdlib only).

Invariants:
- ``r = 0`` is the live origin ("now"). Older nodes expand outward over
  awake-time ticks without rewriting stored coordinates.
- Birth angles are stored as fixed-point micro-radians for deterministic
  SHA-256 hashing across machines.
- Every state change (GENESIS, SPAWN, SPLIT, LINK, REINFORCE, TICK) is
  appended to an immutable hash-chained log. Learning appends delta events;
  it never rewrites prior entries.
- Node splits are strictly bounded by ``max_depth`` and ``max_nodes`` and
  deduplicated per parent by cue ``payload_hash``.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

URAD_SCALE = 1_000_000
THETA_MAX_URAD = round(2.0 * math.pi * URAD_SCALE)  # 6_283_185
PHI_MAX_URAD = round(math.pi * URAD_SCALE)  # 3_141_593
GENESIS_PREV_HASH = "0" * 64

RadiusMode = Literal["linear", "log"]
MetricMode = Literal["angular", "euclidean", "hyperbolic"]


def rad_to_urad(rad: float) -> int:
    return int(round(rad * URAD_SCALE))


def urad_to_rad(urad: int) -> float:
    return urad / URAD_SCALE


def payload_digest(payload: str | bytes) -> str:
    data = payload.encode("utf-8") if isinstance(payload, str) else payload
    return hashlib.sha256(data).hexdigest()


def _canonical_json(obj: dict[str, Any]) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _entry_hash(prev_hash: str, seq: int, op: str, tick: int, body: dict[str, Any]) -> str:
    raw = _canonical_json({
        "prev_hash": prev_hash,
        "seq": seq,
        "op": op,
        "tick": tick,
        "body": body,
    })
    return hashlib.sha256(raw).hexdigest()


def angular_distance_rad(theta1_urad: int, phi1_urad: int, theta2_urad: int, phi2_urad: int) -> float:
    """Great-circle angle in radians between two spherical directions."""
    t1, p1 = urad_to_rad(theta1_urad), urad_to_rad(phi1_urad)
    t2, p2 = urad_to_rad(theta2_urad), urad_to_rad(phi2_urad)
    dot = (
        math.sin(p1) * math.cos(t1) * math.sin(p2) * math.cos(t2)
        + math.cos(p1) * math.cos(p2)
        + math.sin(p1) * math.sin(t1) * math.sin(p2) * math.sin(t2)
    )
    dot = max(-1.0, min(1.0, dot))
    return math.acos(dot)


def _geodesic_angles(theta_urad: int, phi_urad: int, dtheta_urad: int, dphi_urad: int) -> tuple[int, int]:
    """Rotate a direction by a true angular step instead of adding raw angles."""
    t = urad_to_rad(theta_urad)
    p = urad_to_rad(phi_urad)
    dt = dtheta_urad / URAD_SCALE
    dp = dphi_urad / URAD_SCALE
    step = math.hypot(dt, dp)
    if step < 1e-12:
        return _clamp_angles(theta_urad, phi_urad)
    ux, uy, uz = _unit_vec(theta_urad, phi_urad)
    ex, ey, ez = -math.sin(t), 0.0, math.cos(t)
    nx = math.cos(p) * math.cos(t)
    ny = -math.sin(p)
    nz = math.cos(p) * math.sin(t)
    tx, ty, tz = dt * ex + dp * nx, dt * ey + dp * ny, dt * ez + dp * nz
    norm = math.sqrt(tx * tx + ty * ty + tz * tz) or 1.0
    tx, ty, tz = tx / norm, ty / norm, tz / norm
    c, s = math.cos(step), math.sin(step)
    rx, ry, rz = ux * c + tx * s, uy * c + ty * s, uz * c + tz * s
    phi = math.acos(max(-1.0, min(1.0, ry)))
    theta = math.atan2(rz, rx)
    if theta < 0.0:
        theta += 2.0 * math.pi
    return _clamp_angles(rad_to_urad(theta), rad_to_urad(phi))


def _clamp_angles(theta_urad: int, phi_urad: int) -> tuple[int, int]:
    theta = theta_urad % THETA_MAX_URAD
    phi = max(0, min(PHI_MAX_URAD, phi_urad))
    return theta, phi


def _unit_vec(theta_urad: int, phi_urad: int) -> tuple[float, float, float]:
    t, p = urad_to_rad(theta_urad), urad_to_rad(phi_urad)
    sp = math.sin(p)
    return (sp * math.cos(t), math.cos(p), sp * math.sin(t))


@dataclass(slots=True)
class Node:
    id: str
    parent: str | None
    depth: int
    t0: int
    theta_urad: int
    phi_urad: int
    pull: float
    kind: str
    payload_hash: str
    prev_hash: str
    entry_hash: str
    ux: float = 0.0
    uy: float = 1.0
    uz: float = 0.0


@dataclass(slots=True)
class Edge:
    src: str
    dst: str
    kind: str
    weight: float


class SphereMemory:
    """Egocentric r=0 expanding sphere backed by an append-only SHA-256 log."""

    def __init__(
        self,
        *,
        radius_mode: RadiusMode = "log",
        radial_step: float = 0.25,
        max_nodes: int = 2000,
        max_depth: int = 3,
        _skip_genesis: bool = False,
    ) -> None:
        if radius_mode not in ("linear", "log"):
            raise ValueError(f"unsupported radius_mode: {radius_mode!r}")
        if max_nodes < 1:
            raise ValueError("max_nodes must be >= 1")
        if max_depth < 0:
            raise ValueError("max_depth must be >= 0")

        self.radius_mode: RadiusMode = radius_mode
        self.radial_step: float = float(radial_step)
        self.max_nodes: int = int(max_nodes)
        self.max_depth: int = int(max_depth)

        self.t_now: int = 0
        self.nodes: dict[str, Node] = {}
        self.edges: dict[tuple[str, str, str], Edge] = {}
        self.adj: dict[str, list[tuple[str, str, float]]] = {}
        self._parent_cues: dict[str, set[str]] = {}
        self._counter: int = 0
        self.log: list[dict[str, Any]] = []
        self.head_hash: str = GENESIS_PREV_HASH

        if not _skip_genesis:
            self._append("GENESIS", {
                "id": "G0",
                "radius_mode": self.radius_mode,
                "radial_step": self.radial_step,
                "max_nodes": self.max_nodes,
                "max_depth": self.max_depth,
                "payload_hash": payload_digest("genesis"),
            })

    # ------------------------------------------------------------------ #
    # Chain log + deterministic replay
    # ------------------------------------------------------------------ #

    def _append(self, op: str, body: dict[str, Any], *, advance_tick: int = 0) -> dict[str, Any]:
        seq = len(self.log)
        tick = self.t_now + max(0, advance_tick)
        prev_hash = self.head_hash
        ehash = _entry_hash(prev_hash, seq, op, tick, body)
        entry = {
            "seq": seq,
            "op": op,
            "tick": tick,
            "prev_hash": prev_hash,
            "entry_hash": ehash,
            "body": body,
        }
        self._apply(entry)
        self.log.append(entry)
        self.head_hash = ehash
        return entry

    def _apply(self, entry: dict[str, Any]) -> None:
        op = entry["op"]
        tick = int(entry["tick"])
        body = entry["body"]
        self.t_now = max(self.t_now, tick)

        if op == "GENESIS":
            self.radius_mode = body["radius_mode"]
            self.radial_step = float(body["radial_step"])
            self.max_nodes = int(body["max_nodes"])
            self.max_depth = int(body["max_depth"])
            nid = body["id"]
            self.nodes[nid] = Node(
                id=nid,
                parent=None,
                depth=0,
                t0=tick,
                theta_urad=0,
                phi_urad=0,
                pull=0.0,
                kind="genesis",
                payload_hash=body["payload_hash"],
                prev_hash=entry["prev_hash"],
                entry_hash=entry["entry_hash"],
            )
            self.adj.setdefault(nid, [])
        elif op == "TICK":
            pass
        elif op in ("SPAWN", "SPLIT"):
            nid = body["id"]
            parent = body["parent"]
            th_u = int(body["theta_urad"])
            ph_u = int(body["phi_urad"])
            ux, uy, uz = _unit_vec(th_u, ph_u)
            node = Node(
                id=nid,
                parent=parent,
                depth=int(body["depth"]),
                t0=tick,
                theta_urad=th_u,
                phi_urad=ph_u,
                pull=0.0,
                kind=body["kind"],
                payload_hash=body["payload_hash"],
                prev_hash=entry["prev_hash"],
                entry_hash=entry["entry_hash"],
                ux=ux,
                uy=uy,
                uz=uz,
            )
            self.nodes[nid] = node
            self.adj.setdefault(nid, [])
            if parent is not None:
                self._parent_cues.setdefault(parent, set()).add(node.payload_hash)
                self._add_edge(parent, nid, "chain", 1.0)
            self._counter = max(self._counter, int(body.get("counter", self._counter)))
        elif op == "LINK":
            self._add_edge(body["src"], body["dst"], body["kind"], float(body["weight"]))
        elif op == "REINFORCE":
            node = self.nodes[body["id"]]
            node.pull = max(0.0, node.pull + float(body["delta"]))
        else:
            raise ValueError(f"unknown log op: {op!r}")

    def _add_edge(self, src: str, dst: str, kind: str, weight: float) -> None:
        key = (src, dst, kind)
        edge = self.edges.get(key)
        if edge is None:
            self.edges[key] = Edge(src=src, dst=dst, kind=kind, weight=weight)
            self.adj.setdefault(src, []).append((dst, kind, weight))
            self.adj.setdefault(dst, []).append((src, kind, weight))
        else:
            edge.weight = weight
            self.adj[src] = [(d, k, weight if (d == dst and k == kind) else w) for d, k, w in self.adj[src]]
            self.adj[dst] = [(s, k, weight if (s == src and k == kind) else w) for s, k, w in self.adj[dst]]

    def verify_chain(self) -> tuple[bool, str]:
        """Re-hash the entire log and confirm zero gaps or tampering."""
        expected_prev = GENESIS_PREV_HASH
        for i, entry in enumerate(self.log):
            if entry.get("seq") != i:
                return False, f"sequence mismatch at index {i}"
            if entry.get("prev_hash") != expected_prev:
                return False, f"broken prev_hash at seq {i}"
            calc = _entry_hash(
                entry["prev_hash"],
                entry["seq"],
                entry["op"],
                entry["tick"],
                entry["body"],
            )
            if calc != entry.get("entry_hash"):
                return False, f"entry_hash mismatch at seq {i}"
            expected_prev = calc
        if expected_prev != self.head_hash:
            return False, "head_hash mismatch"
        return True, f"ok ({len(self.log)} entries)"

    def save_log(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8") as fh:
            for entry in self.log:
                fh.write(_canonical_json(entry).decode("ascii") + "\n")

    @classmethod
    def load_log(cls, path: str | Path) -> "SphereMemory":
        p = Path(path)
        mem = cls(_skip_genesis=True)
        expected_prev = GENESIS_PREV_HASH
        with p.open("r", encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                line = line.strip()
                if not line:
                    continue
                entry = json.loads(line)
                if entry.get("seq") != i or entry.get("prev_hash") != expected_prev:
                    raise ValueError(f"corrupt chain link at seq {i}")
                calc = _entry_hash(
                    entry["prev_hash"],
                    entry["seq"],
                    entry["op"],
                    entry["tick"],
                    entry["body"],
                )
                if calc != entry.get("entry_hash"):
                    raise ValueError(f"tampered entry_hash at seq {i}")
                mem._apply(entry)
                mem.log.append(entry)
                mem.head_hash = calc
                expected_prev = calc
        if not mem.log:
            raise ValueError("empty sphere-memory log")
        return mem

    # ------------------------------------------------------------------ #
    # Operations
    # ------------------------------------------------------------------ #

    def tick(self, steps: int = 1) -> int:
        if steps < 1:
            return self.t_now
        self._append("TICK", {"steps": int(steps)}, advance_tick=int(steps))
        return self.t_now

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}{self._counter}"

    def spawn(
        self,
        *,
        theta_urad: int,
        phi_urad: int,
        kind: str = "event",
        payload: str | bytes = "",
        parent: str = "G0",
        node_id: str | None = None,
    ) -> Node:
        if len(self.nodes) >= self.max_nodes:
            raise OverflowError(f"max_nodes cap ({self.max_nodes}) reached")
        if parent not in self.nodes:
            raise KeyError(f"unknown parent node: {parent!r}")
        parent_node = self.nodes[parent]
        depth = parent_node.depth + 1
        if depth > self.max_depth:
            raise OverflowError(f"max_depth cap ({self.max_depth}) exceeded")
        theta, phi = _clamp_angles(theta_urad, phi_urad)
        nid = node_id or self._next_id("N")
        if nid in self.nodes:
            raise ValueError(f"duplicate node id: {nid!r}")
        phash = payload_digest(payload or nid)
        self._append("SPAWN", {
            "id": nid,
            "parent": parent,
            "depth": depth,
            "theta_urad": theta,
            "phi_urad": phi,
            "kind": kind,
            "payload_hash": phash,
            "counter": self._counter,
        }, advance_tick=1)
        return self.nodes[nid]

    def split(
        self,
        parent_id: str,
        *,
        cue: str,
        dtheta_urad: int,
        dphi_urad: int,
        kind: str = "sub",
        geodesic: bool = False,
    ) -> Node | None:
        """Fracture a parent node only if ``cue`` is new and caps allow it.

        Returns ``None`` when the cue was already recorded under ``parent_id``
        or when ``max_depth`` / ``max_nodes`` prevents further fracturing.
        """
        if parent_id not in self.nodes:
            raise KeyError(f"unknown parent node: {parent_id!r}")
        if len(self.nodes) >= self.max_nodes:
            return None
        parent = self.nodes[parent_id]
        if parent.depth + 1 > self.max_depth:
            return None
        chash = payload_digest(cue)
        if chash in self._parent_cues.get(parent_id, set()):
            return None
        if geodesic:
            theta, phi = _geodesic_angles(parent.theta_urad, parent.phi_urad, dtheta_urad, dphi_urad)
        else:
            theta, phi = _clamp_angles(parent.theta_urad + dtheta_urad, parent.phi_urad + dphi_urad)
        nid = self._next_id("S")
        self._append("SPLIT", {
            "id": nid,
            "parent": parent_id,
            "depth": parent.depth + 1,
            "theta_urad": theta,
            "phi_urad": phi,
            "kind": kind,
            "payload_hash": chash,
            "counter": self._counter,
            "geodesic": bool(geodesic),
        }, advance_tick=1)
        return self.nodes[nid]

    def link(self, src: str, dst: str, *, kind: str = "assoc", weight: float = 0.5) -> Edge:
        if src not in self.nodes or dst not in self.nodes:
            raise KeyError(f"cannot link unknown nodes: {src!r} -> {dst!r}")
        if src == dst:
            raise ValueError("self-links are not allowed")
        w = max(0.0, float(weight))
        self._append("LINK", {"src": src, "dst": dst, "kind": kind, "weight": w})
        return self.edges[(src, dst, kind)]

    def reinforce(self, node_id: str, delta: float) -> Node:
        """Append a REINFORCE delta event pulling a node inward toward r=0."""
        if node_id not in self.nodes:
            raise KeyError(f"unknown node: {node_id!r}")
        self._append("REINFORCE", {"id": node_id, "delta": float(delta)})
        return self.nodes[node_id]

    # ------------------------------------------------------------------ #
    # Geometry + recall
    # ------------------------------------------------------------------ #

    def radius(self, node_id: str, *, at_tick: int | None = None) -> float:
        node = self.nodes[node_id]
        t = self.t_now if at_tick is None else int(at_tick)
        age = max(0, t - node.t0) * self.radial_step
        base = age if self.radius_mode == "linear" else math.log1p(age)
        return max(0.0, base - node.pull)

    def cartesian(self, node_id: str, *, at_tick: int | None = None) -> tuple[float, float, float]:
        node = self.nodes[node_id]
        r = self.radius(node_id, at_tick=at_tick)
        t = urad_to_rad(node.theta_urad)
        p = urad_to_rad(node.phi_urad)
        return (
            r * math.sin(p) * math.cos(t),
            r * math.cos(p),
            r * math.sin(p) * math.sin(t),
        )

    def hyperbolic_distance_from_cue(
        self,
        node_id: str,
        *,
        cue_theta_urad: int = 0,
        cue_phi_urad: int = 0,
        cue_radius: float = 0.0,
    ) -> float:
        """Hyperbolic law of cosines from a cue shell to a stored node.

        A cue at ``r = 0`` collapses to the node's own radius. Use a small
        ``cue_radius`` when angle should still matter.
        """
        node = self.nodes[node_id]
        r = self.radius(node_id)
        if cue_radius <= 0.0:
            return r
        ct, cp = _clamp_angles(cue_theta_urad, cue_phi_urad)
        cux, cuy, cuz = _unit_vec(ct, cp)
        dot = max(-1.0, min(1.0, cux * node.ux + cuy * node.uy + cuz * node.uz))
        cosh_d = math.cosh(cue_radius) * math.cosh(r) - math.sinh(cue_radius) * math.sinh(r) * dot
        return math.acosh(max(1.0, cosh_d))

    def euclidean_distance(self, a_id: str, b_id: str) -> float:
        ax, ay, az = self.cartesian(a_id)
        bx, by, bz = self.cartesian(b_id)
        return math.sqrt((ax - bx) ** 2 + (ay - by) ** 2 + (az - bz) ** 2)

    def recall(
        self,
        cue_theta_urad: int,
        cue_phi_urad: int,
        *,
        top_k: int = 8,
        working_radius: float | None = None,
        metric: MetricMode = "angular",
        decay: float = 0.6,
        sigma: float = 0.04,
        spread_threshold: float = 0.05,
        cue_radius: float = 0.2,
    ) -> list[tuple[str, float]]:
        """Score nodes by proximity to cue (at r=0) + 1-hop spreading activation.

        In ``angular`` mode, uses a sharp exponential kernel ``exp(-ang / sigma)``
        over cached unit vectors and only spreads activation from nodes above
        ``spread_threshold`` so distant sector neighbors do not drown out exact hits.
        """
        activation: dict[str, float] = {}
        ct, cp = _clamp_angles(cue_theta_urad, cue_phi_urad)
        if metric == "hyperbolic":
            for nid, node in self.nodes.items():
                if nid == "G0":
                    continue
                r = self.radius(nid)
                if working_radius is not None and r > working_radius:
                    continue
                dist = self.hyperbolic_distance_from_cue(
                    nid,
                    cue_theta_urad=ct,
                    cue_phi_urad=cp,
                    cue_radius=cue_radius,
                )
                activation[nid] = 1.0 / (1.0 + dist)
        elif metric == "angular":
            cux, cuy, cuz = _unit_vec(ct, cp)
            inv_sigma = 1.0 / max(1e-6, sigma)
            min_dot = math.cos(min(math.pi, 10.0 * sigma))
            t_now = self.t_now
            r_step = self.radial_step
            is_log = self.radius_mode == "log"
            for nid, node in self.nodes.items():
                if nid == "G0":
                    continue
                dot = cux * node.ux + cuy * node.uy + cuz * node.uz
                if dot < min_dot:
                    continue
                age = (t_now - node.t0) * r_step if t_now > node.t0 else 0.0
                base = math.log1p(age) if is_log else age
                r = base - node.pull if base > node.pull else 0.0
                if working_radius is not None and r > working_radius:
                    continue
                ang = 0.0 if dot >= 1.0 else math.acos(dot)
                activation[nid] = math.exp(-ang * inv_sigma) / (1.0 + 0.15 * r)
        else:
            for nid, node in self.nodes.items():
                if nid == "G0":
                    continue
                r = self.radius(nid)
                if working_radius is not None and r > working_radius:
                    continue
                activation[nid] = 1.0 / (1.0 + r)

        # 1-hop spreading activation along links (chain + assoc) from active seeds
        spread = dict(activation)
        for nid, energy in activation.items():
            if energy < spread_threshold:
                continue
            for nbr, _kind, weight in self.adj.get(nid, ()):
                if nbr == "G0":
                    continue
                spread[nbr] = spread.get(nbr, 0.0) + energy * decay * weight

        ranked = sorted(spread.items(), key=lambda kv: (-kv[1], kv[0]))
        return ranked[: max(1, top_k)]

    def compact(self, cold_radius: float, *, max_pull: float = 0.0) -> dict[str, int]:
        """Evict unreinforced outer-rim leaf sub-particles from live RAM.

        The append-only ``log`` is never modified, so ``save_log`` + ``load_log``
        still re-hydrates the full sphere and passes ``verify_chain()``.
        """
        has_children = {n.parent for n in self.nodes.values() if n.parent is not None}
        evict = [
            nid for nid, node in self.nodes.items()
            if nid != "G0"
            and node.depth >= 2
            and nid not in has_children
            and node.pull <= max_pull
            and self.radius(nid) > cold_radius
        ]
        evict_set = set(evict)
        if not evict_set:
            return {"evicted_nodes": 0, "evicted_edges": 0, "live_nodes": len(self.nodes)}

        for nid in evict_set:
            del self.nodes[nid]
            self.adj.pop(nid, None)
            self._parent_cues.pop(nid, None)

        evicted_edges = 0
        for key in list(self.edges):
            src, dst, _kind = key
            if src in evict_set or dst in evict_set:
                del self.edges[key]
                evicted_edges += 1

        for nid, nbrs in self.adj.items():
            self.adj[nid] = [(d, k, w) for d, k, w in nbrs if d not in evict_set]

        return {
            "evicted_nodes": len(evict_set),
            "evicted_edges": evicted_edges,
            "live_nodes": len(self.nodes),
        }
