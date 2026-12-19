# Design — View-only 3D Sphere Monitor

**Date:** 2026-12-19  
**Repo:** `/mnt/seagate/maka/projects/PycharmProjects/sphere-memory`  
**Status:** Implemented  
**Prior monitor:** loopback 2D polar canvas at `127.0.0.1:8765`  
**Framework:** Requirements, High-Level Design, Deep Dive, Scale & Reliability, Trade-off Analysis

## Goal

Replace the current 2D polar plot with a view-only 3D globe so live sphere growth can be inspected in space. The demo continues to tick. Interactive spawn / split / link / reinforce / recall controls stay for a later pass.

## Out of scope

- Interactive testing controls
- Experiment 007 harness and MITRE encoder changes
- Wiring into Aconitum
- Three.js, npm, WebGL engine, or any new Python package
- Changing birth coordinates, radius math, or the hash chain

---

## 1. Requirements

### Functional requirements

- Serve the monitor on `127.0.0.1` only.
- Draw each live node at the same Cartesian point `SphereMemory.cartesian()` already computes from `(r, theta, phi)`.
- Draw chain and association edges between those 3D points.
- Mark `r = 0` as the origin.
- Color reinforced nodes gold and other nodes cyan; draw `depth > 1` nodes smaller.
- Keep the HUD: `t_now`, node count, edge count, `max_r`, `chain_ok`.
- Let the viewer drag to orbit and scroll to zoom.
- Keep the current demo: capped sphere, one tick per second, expansion visible as `t` advances.
- `--log PATH` still replays a saved JSONL sphere; a tampered log still refuses to draw.

### Non-functional requirements

| Gate | Check | Pass |
|------|--------|------|
| G8 | bind host | `127.0.0.1` only; any other host refused |
| G9 | snapshot JSON | existing fields plus per-node `x`, `y`, `z` |
| G11 | Cartesian honesty | snapshot `x,y,z` equals `mem.cartesian(id)` |
| G12 | page | `GET /` returns HTML that draws a canvas globe |
| G13 | live demo | `t_now` and `max_r` increase while the demo runs |

### Constraints

- Python 3.11+ standard library only in `src/sphere_memory/`.
- Browser code is vanilla JS and Canvas 2D. No CDN.
- Demo `max_nodes <= 200`, `max_depth = 3`.
- Radius is computed on read. Birth angles stay immutable.
- Monitor never binds `0.0.0.0`.

---

## 2. High-Level Design

```text
SphereMemory (demo or --log)
        |
        v
snapshot_from_memory()
  nodes: id, theta, phi, r, pull, kind, depth, x, y, z
        |
        v
GET /snapshot  ----->  browser canvas
GET /            HTML + orbit/zoom camera
```

1. Python owns the sphere and computes `r` and `(x, y, z)` on read.
2. The page polls `/snapshot` every 250 ms.
3. JS applies the current camera, projects points, and redraws nodes and edges.
4. Mouse drag updates yaw/pitch. Wheel updates camera distance.
5. The browser never writes coordinates back.

---

## 3. Deep Dive

### Coordinates

Use the engine conversion already in `core.py`:

```text
x = r * sin(φ) * cos(θ)
y = r * cos(φ)
z = r * sin(φ) * sin(θ)
```

`snapshot_from_memory()` calls `mem.cartesian(nid)` and stores the three floats. The canvas uses those values. It does not re-derive a second formula.

### Camera and projection

- World: `+y` is up, matching `cartesian()`.
- Camera looks at the origin.
- Yaw rotates around `+y`. Pitch rotates around the camera right axis.
- Perspective: nearer points draw larger; a point behind the camera is skipped.
- Default camera distance scales with `max(1.0, max_r)` so the growing demo stays in frame until the user zooms.
- Drag: left-button move changes yaw/pitch.
- Wheel: zoom in/out with a clamp so the camera cannot sit on the origin or fly to infinity.

### Drawing order

1. Clear canvas.
2. Draw a faint origin marker.
3. Draw edges.
4. Draw nodes, far-to-near, so nearer nodes sit on top.
5. Update HUD from the same snapshot.

### Demo placement

The current demo puts every parent at `phi = 1.2` and only varies `theta`. That is a thin ring, which hid the missing `phi` in the 2D plot. The 3D demo keeps the same node count and caps, and spreads parents across both `theta` and `phi` so the globe is visibly volumetric.

### Error handling

- Non-loopback bind raises `SystemExit` before listen.
- Tampered `--log` raises `SystemExit` before drawing.
- `/snapshot` failure returns HTTP 500 with the error; the page keeps the last good frame and shows the HUD error text.
- Unknown path returns 404.

### Tests

| Test | Asserts | Gate |
|------|---------|------|
| `test_monitor_snapshot_shape` | existing G9 fields still present | G9 |
| `test_monitor_snapshot_cartesian` | each node's `x,y,z` equals `mem.cartesian(id)` | G11 |
| `test_monitor_rejects_nonlocal_bind` | `0.0.0.0` refused | G8 |
| `test_monitor_page_is_3d_canvas` | `GET /` HTML contains canvas and orbit handlers | G12 |

Browser verification after implementation: globe visible, HUD `t` advances, drag changes the view, zoom changes scale.

---

## 4. Scale and Reliability

- Demo stays at 17 nodes plus genesis, well under 200.
- Snapshot remains a full scan of live nodes; fine at this cap.
- Single process, loopback, one writer.
- Canvas 2D projection is enough for this node count.
- Revisit WebGL only if a later testing lab draws thousands of nodes.

---

## 5. Trade-off Analysis

| Decision | Choice | Trade-off |
|----------|--------|-----------|
| Renderer | Canvas 2D perspective + orbit | No new deps; not a GPU scene graph |
| Coordinates | Server `cartesian()` | One formula; snapshot grows by three floats |
| Camera | Drag orbit + wheel zoom | Enough to inspect the far side |
| Demo angles | Spread `theta` and `phi` | Globe looks 3D; demo IDs/counts stay the same |
| Controls | View-only this pass | Testing buttons come next |
| Bind | `127.0.0.1` | Local inspection only |

**Rejected for this pass:** Three.js, raw WebGL, interactive mutation controls, changing recall math.

## Success

The pass is complete when pytest covers G8/G9/G11/G12, the monitor serves on `127.0.0.1:8765`, the browser shows a rotatable 3D globe of the live demo, and `t_now` / `max_r` advance while it runs.
