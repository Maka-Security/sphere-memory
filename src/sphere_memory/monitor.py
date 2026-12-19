"""Loopback live monitor for expanding sphere growth (stdlib-only)."""

from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from sphere_memory.core import SphereMemory, rad_to_urad

_PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>sphere-memory monitor</title>
<style>
html, body { margin: 0; height: 100%; background: #111; color: #ddd; font: 16px sans-serif; }
#hud, #controls { padding: 8px 12px; }
button { background: #222; color: #ddd; border: 1px solid #444; padding: 4px 10px; }
#scrub { width: min(96vw, 760px); margin: 0 12px 8px; }
canvas { display: block; margin: 0 auto; background: #000; width: min(100vw, calc(100vh - 40px)); height: auto; cursor: grab; }
canvas:active { cursor: grabbing; }
</style></head>
<body>
<div id="hud">loading</div>
<div id="controls">
  <button id="pause" type="button">Pause</button>
  <button id="next" type="button">Next</button>
  <button id="live" type="button">Live</button>
  <input id="scrub" type="range" min="0" max="0" value="0" />
</div>
<canvas id="c" width="800" height="800"></canvas>
<script>
const c = document.getElementById('c');
const ctx = c.getContext('2d');
let yaw = 0.7, pitch = 0.35, dist = 8, userZoom = false;
let dragging = false, lastX = 0, lastY = 0;
let lastSnap = null;
let scrubbing = false;

function rotate(x, y, z) {
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  const x1 = x * cy + z * sy;
  const z1 = -x * sy + z * cy;
  const y1 = y;
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const y2 = y1 * cp - z1 * sp;
  const z2 = y1 * sp + z1 * cp;
  return [x1, y2, z2];
}

function project(x, y, z) {
  const [x1, y1, z1] = rotate(x, y, z);
  const depth = dist - z1;
  if (depth < 0.15) return null;
  const f = 420 / depth;
  return [400 + x1 * f, 400 - y1 * f, depth];
}

function cameraFloor(snap) {
  return Math.max(2.0, snap.max_r + 1.5);
}

function draw(snap) {
  const scene = snap.scenario ? `${snap.scenario} / ${snap.step || ''} ` : '';
  const frame = snap.frame_count ? ` frame=${(snap.frame_index ?? 0) + 1}/${snap.frame_count}` : '';
  const mode = snap.live_follow ? ' [LIVE]' : (snap.scrubbing ? ' [scrub]' : ' [history]');
  const verdict = snap.highlight_status === 'miss' ? ' RESULT=MISS' : (snap.highlight_status === 'hit' ? ' RESULT=HIT' : '');
  document.getElementById('hud').textContent =
    `${scene}${frame}${mode}${verdict} t=${snap.t_now} nodes=${snap.node_count} edges=${snap.edge_count} max_r=${snap.max_r.toFixed(2)} chain=${snap.chain_ok}`;
  const scrub = document.getElementById('scrub');
  if (snap.frame_count && !scrubbing) {
    scrub.max = Math.max(0, snap.frame_count - 1);
    scrub.value = snap.frame_index ?? scrub.max;
  }
  const floor = cameraFloor(snap);
  if (!userZoom) dist = Math.max(6.0, snap.max_r * 2.8 + 3.0);
  if (dist < floor) dist = floor;
  ctx.clearRect(0, 0, c.width, c.height);
  const origin = project(0, 0, 0);
  if (origin) {
    ctx.strokeStyle = '#333';
    ctx.beginPath(); ctx.arc(origin[0], origin[1], 7, 0, 6.28); ctx.stroke();
  }
  const pos = {};
  for (const n of snap.nodes) {
    pos[n.id] = project(n.x, n.y, n.z);
  }
  ctx.strokeStyle = '#456';
  for (const e of snap.edges) {
    const a = pos[e.src], b = pos[e.dst];
    if (!a || !b) continue;
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
  }
  const ordered = snap.nodes.slice().sort((a, b) => {
    const da = pos[a.id] ? pos[a.id][2] : -1;
    const db = pos[b.id] ? pos[b.id][2] : -1;
    return db - da;
  });
  for (const n of ordered) {
    const p = pos[n.id];
    if (!p) continue;
    const base = n.depth > 1 ? 5 : 8;
    const size = Math.max(4, base * (dist / p[2]));
    const hot = (snap.highlights || []).includes(n.id);
    const st = snap.highlight_status || 'neutral';
    if (hot && st === 'miss') ctx.fillStyle = '#e53935';
    else if (hot && st === 'hit') ctx.fillStyle = '#43a047';
    else if (hot) ctx.fillStyle = '#fff';
    else ctx.fillStyle = n.pull > 0 ? '#f4c542' : '#6cf';
    ctx.beginPath(); ctx.arc(p[0], p[1], size, 0, 6.28); ctx.fill();
  }
}

async function tick() {
  try {
    const snap = await (await fetch('/snapshot')).json();
    if (snap.error) throw new Error(snap.error);
    lastSnap = snap;
    draw(snap);
  } catch (err) {
    if (lastSnap) draw(lastSnap);
    document.getElementById('hud').textContent = 'snapshot error: ' + err;
  }
  setTimeout(tick, 250);
}

c.addEventListener('mousedown', (ev) => {
  dragging = true; lastX = ev.clientX; lastY = ev.clientY;
});
window.addEventListener('mouseup', () => { dragging = false; });
window.addEventListener('mousemove', (ev) => {
  if (!dragging) return;
  yaw += (ev.clientX - lastX) * 0.01;
  pitch += (ev.clientY - lastY) * 0.01;
  pitch = Math.max(-1.2, Math.min(1.2, pitch));
  lastX = ev.clientX; lastY = ev.clientY;
  if (lastSnap) draw(lastSnap);
});
c.addEventListener('wheel', (ev) => {
  ev.preventDefault();
  userZoom = true;
  dist *= ev.deltaY > 0 ? 1.1 : 0.9;
  const floor = lastSnap ? cameraFloor(lastSnap) : 2.0;
  dist = Math.max(floor, Math.min(80.0, dist));
  if (lastSnap) draw(lastSnap);
}, {passive: false});

document.getElementById('pause').addEventListener('click', () => {
  fetch('/control', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action:'pause'})});
});
document.getElementById('next').addEventListener('click', () => {
  fetch('/control', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action:'next'})});
});
document.getElementById('live').addEventListener('click', () => {
  scrubbing = false;
  fetch('/control', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action:'live'})});
});
const scrubEl = document.getElementById('scrub');
scrubEl.addEventListener('pointerdown', () => { scrubbing = true; });
scrubEl.addEventListener('input', () => {
  scrubbing = true;
  fetch('/control', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action:'scrub', index: Number(scrubEl.value)})});
});
scrubEl.addEventListener('pointerup', () => {
  if (Number(scrubEl.value) >= Number(scrubEl.max)) {
    scrubbing = false;
    fetch('/control', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action:'live'})});
  }
});
tick();
</script>
</body></html>
"""


def page_html() -> str:
    return _PAGE


def require_loopback(host: str) -> None:
    if host != "127.0.0.1":
        raise SystemExit(f"monitor refuses non-loopback bind: {host}")


def snapshot_from_memory(
    mem: SphereMemory,
    *,
    scenario: str = "",
    step: str = "",
    paused: bool = False,
    highlights: list[str] | None = None,
    highlight_status: str = "neutral",
) -> dict[str, Any]:
    ok, msg = mem.verify_chain()
    nodes = []
    max_r = 0.0
    for nid, node in mem.nodes.items():
        r = mem.radius(nid)
        max_r = max(max_r, r)
        x, y, z = mem.cartesian(nid)
        nodes.append({
            "id": nid,
            "theta": node.theta_urad / 1_000_000,
            "phi": node.phi_urad / 1_000_000,
            "r": r,
            "x": x,
            "y": y,
            "z": z,
            "pull": node.pull,
            "kind": node.kind,
            "depth": node.depth,
        })
    edges = [{"src": e.src, "dst": e.dst, "kind": e.kind} for e in mem.edges.values()]
    return {
        "t_now": mem.t_now,
        "max_r": max_r,
        "node_count": len(mem.nodes),
        "edge_count": len(mem.edges),
        "chain_ok": ok,
        "chain_msg": msg,
        "nodes": nodes,
        "edges": edges,
        "scenario": scenario,
        "step": step,
        "paused": paused,
        "highlights": list(highlights or []),
        "highlight_status": highlight_status,
    }


def _demo_memory() -> SphereMemory:
    mem = SphereMemory(radius_mode="log", radial_step=0.25, max_nodes=200, max_depth=3)
    parents = []
    for i in range(8):
        n = mem.spawn(
            theta_urad=rad_to_urad(i * 0.7),
            phi_urad=rad_to_urad(0.45 + (i % 4) * 0.55),
            payload=f"demo-{i}",
            kind="event",
        )
        parents.append(n)
        mem.split(n.id, cue=f"demo-child-{i}", dtheta_urad=80_000, dphi_urad=40_000)
    mem.link(parents[0].id, parents[1].id, kind="assoc", weight=0.8)
    mem.reinforce(parents[0].id, 1.0)
    return mem


def serve(
    host: str = "127.0.0.1",
    port: int = 8765,
    log_path: str | None = None,
    lab: Any | None = None,
) -> None:
    require_loopback(host)
    if lab is not None:
        mem = lab.mem
        live = False
        lock = lab.lock
    elif log_path:
        try:
            mem = SphereMemory.load_log(log_path)
        except ValueError as exc:
            raise SystemExit(f"refusing tampered or broken log: {exc}") from exc
        live = False
        lock = threading.Lock()
    else:
        mem = _demo_memory()
        live = True
        lock = threading.Lock()

    def grow() -> None:
        while live:
            time.sleep(1.0)
            with lock:
                if len(mem.nodes) < mem.max_nodes:
                    mem.tick(1)

    if live:
        threading.Thread(target=grow, daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/":
                body = page_html().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/snapshot":
                try:
                    if lab is None:
                        with lock:
                            payload = snapshot_from_memory(mem)
                    else:
                        payload = lab.snapshot_payload()
                    code = 200
                except Exception as exc:  # pragma: no cover
                    payload = {"error": str(exc)}
                    code = 500
                body = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_error(404)

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path != "/control" or lab is None:
                self.send_error(404)
                return
            length = int(self.headers.get("Content-Length", "0") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
                action = data.get("action")
            except json.JSONDecodeError:
                self.send_error(400)
                return
            if action == "pause":
                lab.paused = not lab.paused
            elif action == "next":
                lab.paused = False
                lab.advance.set()
            elif action == "scrub":
                lab.scrub_to(int(data.get("index", 0)))
            elif action == "live":
                lab.follow_live()
            else:
                self.send_error(400)
                return
            body = b'{"ok":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.serve_forever()


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Live sphere-memory monitor")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--log", default=None)
    args = p.parse_args(argv)
    serve(args.host, args.port, args.log)


if __name__ == "__main__":
    main()
